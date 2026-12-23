from pydantic import BaseModel

class Order(BaseModel):
    customer_id: str
    item: str
    total_price: float
    status: str


def group_orders_by_customer_id(orders: list[Order]) -> dict:
    """Group orders by customer_id, returning a dictionary with customer_id as keys and lists of orders as values."""

    customer_ids = {order.customer_id for order in orders} # 把orders中的customer id提取出来
    grouped = dict.fromkeys(customer_ids, []) # 创建一个字典，key是customer id，value是空列表
    for order in orders:
        grouped[order.customer_id].append(order) # 把order添加到对应的customer id的列表中
    return grouped