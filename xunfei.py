from sparkai.llm.llm import ChatSparkLLM, ChunkPrintHandler
from sparkai.core.messages import ChatMessage
import time
# 导入点餐相关后端模块
from menu_data import get_dish_price, get_dish_stock, get_full_menu
from backend_service import cart_service

print("本地GMT时间：", time.strftime("%a, %d %b %Y %H:%M:%S GMT", time.gmtime()))

# -------------------------- 配置API参数 --------------------------
# 从讯飞开放平台获取的密钥信息（请替换为你自己的）
SPARKAI_URL = "wss://spark-api.xf-yun.com/v3.1/chat"  # Spark Pro对应URL
SPARKAI_APP_ID = "9fae78ee"
SPARKAI_API_SECRET = "YTg5ZGUzZmI4ZjljNTAzOTc4OTQxNWYy"
SPARKAI_API_KEY = "ba9c324202671ff4069dab17d17f5d22"
SPARKAI_DOMAIN = "generalv3"  # Spark Pro对应domain参数

# -------------------------- 业务逻辑处理函数 --------------------------
def extract_order_intent(user_query):
    """
    提取用户点餐意图（简化版，实际可结合NLP更精准解析）
    返回意图类型和关键信息：如添加购物车、查价格、查库存、算总价等
    """
    intent = None
    dish_name = None
    quantity = 1  # 默认数量1
    user_query = user_query.lower()
    
    # 关键词匹配意图
    if "添加" in user_query and ("购物车" in user_query or "点" in user_query):
        intent = "add_to_cart"
        # 提取菜品名称（简化版，实际可优化正则匹配）
        for category, dishes in get_full_menu().items():
            for dish in dishes.keys():
                if dish in user_query:
                    dish_name = dish
                    # 提取数量（简化版）
                    import re
                    num_match = re.search(r'(\d+)份', user_query)
                    if num_match:
                        quantity = int(num_match.group(1))
                    break
            if dish_name:
                break
    elif "价格" in user_query or "多少钱" in user_query:
        intent = "query_price"
        for category, dishes in get_full_menu().items():
            for dish in dishes.keys():
                if dish in user_query:
                    dish_name = dish
                    break
            if dish_name:
                break
    elif "库存" in user_query or "还有吗" in user_query:
        intent = "query_stock"
        for category, dishes in get_full_menu().items():
            for dish in dishes.keys():
                if dish in user_query:
                    dish_name = dish
                    break
            if dish_name:
                break
    elif "总价" in user_query or "购物车合计" in user_query:
        intent = "calculate_total"
    elif "购物车" in user_query and ("查看" in user_query or "详情" in user_query):
        intent = "query_cart"
    elif "菜单" in user_query or "有什么" in user_query:
        intent = "query_menu"
    
    return {
        "intent": intent,
        "dish_name": dish_name,
        "quantity": quantity,
        "user_id": "default_user_001"  # 默认用户ID，实际可从会话获取
    }

def handle_order_intent(intent_info):
    """处理点餐意图，调用后端服务并返回结果"""
    intent = intent_info["intent"]
    dish_name = intent_info["dish_name"]
    quantity = intent_info["quantity"]
    user_id = intent_info["user_id"]
    
    # 根据意图调用对应后端方法
    if intent == "add_to_cart":
        if not dish_name:
            return "未识别到具体菜品名称，请告诉我你想添加什么菜品到购物车~"
        result = cart_service.add_to_cart(user_id, dish_name, quantity)
        return result["msg"]
    elif intent == "query_price":
        if not dish_name:
            return "未识别到具体菜品名称，请告诉我你想查询哪个菜品的价格~"
        price = get_dish_price(dish_name)
        if price:
            return f"{dish_name}的价格是：{price}元/份"
        else:
            return f"抱歉，暂无{dish_name}这个菜品的价格信息"
    elif intent == "query_stock":
        if not dish_name:
            return "未识别到具体菜品名称，请告诉我你想查询哪个菜品的库存~"
        stock = get_dish_stock(dish_name)
        if stock:
            return f"{dish_name}当前库存：{stock}份"
        else:
            return f"抱歉，暂无{dish_name}这个菜品的库存信息"
    elif intent == "calculate_total":
        result = cart_service.calculate_cart_total(user_id)
        return f"{result['msg']}，购物车总价：{result['total']}元"
    elif intent == "query_cart":
        result = cart_service.get_cart_detail(user_id)
        if not result["success"]:
            return result["msg"]
        cart_info = "你的购物车详情：\n"
        for item in result["cart"]:
            cart_info += f"- {item['dish_name']}：{item['quantity']}份，单价{item['price']}元，小计{item['subtotal']}元\n"
        cart_info += f"合计：{cart_service.calculate_cart_total(user_id)['total']}元"
        return cart_info
    elif intent == "query_menu":
        menu = get_full_menu()
        menu_info = "当前可点菜单：\n"
        for category, dishes in menu.items():
            menu_info += f"\n【{category}】\n"
            for dish, info in dishes.items():
                menu_info += f"- {dish}：{info['price']}元/份（库存{info['stock']}份）\n"
        return menu_info
    else:
        return None  # 无匹配意图，交给AI通用回答

def get_xunfei_reply(user_question, user_id="default_user_001"):
    """
    整合业务逻辑+讯飞LLM生成回复
    :param user_question: 用户输入
    :param user_id: 用户ID
    :return: 结合业务结果的AI回复
    """
    # 1. 提取意图并处理业务逻辑
    intent_info = extract_order_intent(user_question)
    # 替换用户ID为实际传入的ID
    intent_info["user_id"] = user_id
    business_response = handle_order_intent(intent_info)

    # 2. 初始化星火大模型客户端
    spark = ChatSparkLLM(
        spark_api_url=SPARKAI_URL,
        spark_app_id=SPARKAI_APP_ID,
        spark_api_key=SPARKAI_API_KEY,
        spark_api_secret=SPARKAI_API_SECRET,
        spark_llm_domain=SPARKAI_DOMAIN,
        streaming=False,  # 关闭流式输出，一次性获取完整回复
    )

    # 3. 构建强制基于业务结果的提示词
    system_prompt = f"""
你是一个专业的智能点餐助手，必须严格基于以下业务结果回答用户问题，禁止编造任何信息：
【业务处理结果】
{business_response if business_response else "未识别到具体点餐意图，请友好引导用户提问（如查价格、加购、查菜单等）"}

【回答要求】
1. 必须使用业务处理结果中的信息，不能添加无关内容；
2. 语气友好、口语化，符合点餐场景；
3. 只回答和点餐相关的问题，无关问题请引导用户点餐；
4. 若业务结果为空，仅回复："请问你想点什么菜？可以查看菜单、查询菜品价格/库存，或添加菜品到购物车~"
"""

    # 4. 构建对话消息
    messages = [
        ChatMessage(role='system', content=system_prompt),
        ChatMessage(role='user', content=user_question)
    ]

    # 5. 发起API调用
    handler = ChunkPrintHandler()
    response = spark.generate([messages], callbacks=[handler])

    # 6. 解析并返回模型回复
    answer = response.generations[0][0].text.strip()
    # 兜底：如果AI回复为空，直接返回业务结果
    return answer if answer else (business_response or "请问你想点什么菜？可以查看菜单、查询菜品价格/库存，或添加菜品到购物车~")

# -------------------------- 主逻辑 --------------------------
if __name__ == '__main__':
    # 测试用例
    user_question = "帮我添加2份鱼香肉丝到购物车，再告诉我购物车总价是多少"
    reply = get_xunfei_reply(user_question)
    print("===== 智能点餐助手回复 =====")
    print(reply)