# routes/cart.py (modified)
from fastapi import APIRouter, HTTPException, status, Depends
from sqlmodel import Session, select
from database.connection import get_session
from models.cart import Cart, CartItem, CartItemAdd, CartUpdate
from models.users import User
from models.motherboard import Motherboard
from models.processor import Processor
from models.graphics_card import GraphicsCard
from models.computer import Computer
from models.interaction import UserInteraction
cart_router = APIRouter(tags=["Cart"])
# Добавление товара в корзину
@cart_router.post("/add")
async def add_to_cart(item: CartItemAdd, user_id: int, session: Session = Depends(get_session)):
    user = session.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")
    item_price = 0
    if item.item_type == "motherboard":
        db_item = session.get(Motherboard, item.item_id)
    elif item.item_type == "processor":
        db_item = session.get(Processor, item.item_id)
    elif item.item_type == "graphics_card":
        db_item = session.get(GraphicsCard, item.item_id)
    elif item.item_type == "computer":
        db_item = session.get(Computer, item.item_id)
    else:
        raise HTTPException(status_code=400, detail="Неверный тип товара")
    if not db_item:
        raise HTTPException(status_code=404, detail="Товар не найден")
    if not db_item.in_stock or db_item.stock_quantity < item.quantity:
        raise HTTPException(status_code=400, detail="Недостаточно товара на складе")
    item_price = db_item.price
    cart = session.exec(select(Cart).where(Cart.user_id == user_id)).first()
    if not cart:
        cart = Cart(user_id=user_id)
        session.add(cart)
        session.commit()
        session.refresh(cart)
    existing_item = session.exec(
        select(CartItem).where(
            CartItem.cart_id == cart.id,
            CartItem.item_type == item.item_type,
            CartItem.item_id == item.item_id
        )
    ).first()
    if existing_item:
        existing_item.quantity += item.quantity
        existing_item.price = item_price * existing_item.quantity
    else:
        new_item = CartItem(
            cart_id=cart.id,
            item_type=item.item_type,
            item_id=item.item_id,
            quantity=item.quantity,
            price=item_price * item.quantity
        )
        session.add(new_item)
    cart.total_price = sum(item.price for item in cart.items)
    cart.item_count = sum(item.quantity for item in cart.items)
    session.commit()
    return {"message": "Товар добавлен в корзину", "cart_id": cart.id}
# Просмотр корзины
@cart_router.get("/{user_id}")
async def get_cart(user_id: int, session: Session = Depends(get_session)):
    cart = session.exec(select(Cart).where(Cart.user_id == user_id)).first()
    if not cart:
        return {"message": "Корзина пуста", "items": [], "total_price": 0, "item_count": 0}
    # Получаем детали товаров
    items_with_details = []
    for item in cart.items:
        item_detail = {"cart_item_id": item.id, "item_type": item.item_type,
                       "item_id": item.item_id, "quantity": item.quantity, "price": item.price}
        if item.item_type == "motherboard":
            product = session.get(Motherboard, item.item_id)
        elif item.item_type == "processor":
            product = session.get(Processor, item.item_id)
        elif item.item_type == "graphics_card":
            product = session.get(GraphicsCard, item.item_id)
        elif item.item_type == "computer":
            product = session.get(Computer, item.item_id)
        if product:
            item_detail["product_name"] = product.name
            item_detail["product_price"] = product.price
        items_with_details.append(item_detail)
    return {
        "cart_id": cart.id,
        "items": items_with_details,
        "total_price": cart.total_price,
        "item_count": cart.item_count
    }
# Обновление количества товара в корзине
@cart_router.put("/update/{cart_item_id}")
async def update_cart_item(cart_item_id: int, update_data: CartUpdate, session: Session = Depends(get_session)):
    cart_item = session.get(CartItem, cart_item_id)
    if not cart_item:
        raise HTTPException(status_code=404, detail="Элемент корзины не найден")
    # Проверяем наличие товара на складе
    if update_data.quantity <= 0:
        raise HTTPException(status_code=400, detail="Количество должно быть больше 0")
    cart_item.quantity = update_data.quantity
    # Получаем цену товара
    if cart_item.item_type == "motherboard":
        product = session.get(Motherboard, cart_item.item_id)
    elif cart_item.item_type == "processor":
        product = session.get(Processor, cart_item.item_id)
    elif cart_item.item_type == "graphics_card":
        product = session.get(GraphicsCard, cart_item.item_id)
    elif cart_item.item_type == "computer":
        product = session.get(Computer, cart_item.item_id)
    if product:
        if product.stock_quantity < update_data.quantity:
            raise HTTPException(status_code=400, detail="Недостаточно товара на складе")
        cart_item.price = product.price * update_data.quantity
    else:
        raise HTTPException(status_code=404, detail="Товар не найден")
    # Обновляем общую стоимость корзины
    cart = session.get(Cart, cart_item.cart_id)
    if cart:
        cart.total_price = sum(item.price for item in cart.items)
        cart.item_count = sum(item.quantity for item in cart.items)
    session.commit()
    return {"message": "Корзина обновлена"}
# Удаление элемента из корзины
@cart_router.delete("/item/{cart_item_id}")
async def remove_from_cart(cart_item_id: int, session: Session = Depends(get_session)):
    cart_item = session.get(CartItem, cart_item_id)
    if not cart_item:
        raise HTTPException(status_code=404, detail="Элемент корзины не найден")
    cart = session.get(Cart, cart_item.cart_id)
    session.delete(cart_item)
    session.commit()
    if cart:
        cart.total_price = sum(item.price for item in cart.items)
        cart.item_count = sum(item.quantity for item in cart.items)
        session.commit()
    return {"message": "Товар удален из корзины"}
# Очистка всей корзины
@cart_router.delete("/clear/{user_id}")
async def clear_cart(user_id: int, session: Session = Depends(get_session)):
    cart = session.exec(select(Cart).where(Cart.user_id == user_id)).first()
    if not cart:
        raise HTTPException(status_code=404, detail="Корзина не найдена")
    # Удаляем все элементы корзины
    for item in cart.items:
        session.delete(item)
    cart.total_price = 0
    cart.item_count = 0
    session.commit()
    return {"message": "Корзина очищена"}
# Оформление заказа
@cart_router.post("/checkout/{user_id}")
async def checkout(user_id: int, session: Session = Depends(get_session)):
    cart = session.exec(select(Cart).where(Cart.user_id == user_id)).first()
    if not cart or not cart.items:
        raise HTTPException(status_code=400, detail="Корзина пуста")
    # Проверяем наличие всех товаров
    for item in cart.items:
        if item.item_type == "motherboard":
            product = session.get(Motherboard, item.item_id)
        elif item.item_type == "processor":
            product = session.get(Processor, item.item_id)
        elif item.item_type == "graphics_card":
            product = session.get(GraphicsCard, item.item_id)
        elif item.item_type == "computer":
            product = session.get(Computer, item.item_id)
        if not product:
            raise HTTPException(status_code=404, detail=f"Товар {item.item_type} ID {item.item_id} не найден")
        if product.stock_quantity < item.quantity:
            raise HTTPException(
                status_code=400,
                detail=f"Недостаточно товара {product.name} на складе. Доступно: {product.stock_quantity}"
            )
    # Списываем товары со склада
    for item in cart.items:
        if item.item_type == "motherboard":
            product = session.get(Motherboard, item.item_id)
        elif item.item_type == "processor":
            product = session.get(Processor, item.item_id)
        elif item.item_type == "graphics_card":
            product = session.get(GraphicsCard, item.item_id)
        elif item.item_type == "computer":
            product = session.get(Computer, item.item_id)
        if product:
            product.stock_quantity -= item.quantity
            if product.stock_quantity <= 0:
                product.in_stock = False
    session.commit()  # Сохраняем изменения stock_quantity

    # Добавляем взаимодействия 'purchase'
    for item in cart.items:
        inter = UserInteraction(
            user_id=user_id,
            item_type=item.item_type,
            item_id=item.item_id,
            interaction_type='purchase'
        )
        session.add(inter)
    session.commit()  # Сохраняем purchase interactions

    # Очищаем корзину
    for item in cart.items:
        session.delete(item)
    cart.total_price = 0
    cart.item_count = 0
    session.commit()
    return {
        "message": "Заказ оформлен успешно",
        "order_total": cart.total_price,
        "items_count": len(cart.items)
    }