# routes/web.py
from fastapi import APIRouter, Request, Form, Depends, HTTPException
from fastapi.templating import Jinja2Templates
from fastapi.responses import RedirectResponse, HTMLResponse
from sqlmodel import Session, select
from sqlalchemy.orm import selectinload
from database.connection import get_session
from models.motherboard import Motherboard
from models.processor import Processor
from models.graphics_card import GraphicsCard
from models.computer import Computer
from models.cart import Cart, CartItem
from models.users import User
from models.interaction import UserInteraction
from models.rating import UserItemRating
from services.ml_recommendation_service import (
    get_personal_recommendations_ml,
    get_cart_recommendations_ml,
    get_similar_items_ml,
    convert_product_for_display
)
from services.recommendation_service import (
    get_personal_recommendations as algo_recommendations,
    get_cart_recommendations as algo_cart_recommendations,
    get_similar_items as algo_similar_items
)
import json
from datetime import datetime

# Создание веб-маршрута
web_router = APIRouter()
templates = Jinja2Templates(directory="templates")

# Переменная для хранения текущего пользователя
current_user_id = None


def get_cart_item_count(user_id: int, session: Session) -> int:
    """Получить количество товаров в корзине пользователя."""
    if not user_id:
        return 0
    cart = session.exec(select(Cart).where(Cart.user_id == user_id)).first()
    return cart.item_count if cart else 0


def get_recommendations_for_user(user_id: int, session: Session, top_k: int = 5):
    """Получить персональные рекомендации с ML fallback."""
    try:
        recs = get_personal_recommendations_ml(user_id, session, top_k)
        return [
            {'type': rec['type'], 'product': convert_product_for_display(rec['product'], rec['type'], session)}
            for rec in recs
        ]
    except Exception:
        # Fallback на алгоритмический подход
        try:
            recs = algo_recommendations(user_id, session, top_k)
            return [
                {'type': rec['type'], 'product': convert_product_for_display(rec['product'], rec['type'], session)}
                for rec in recs
            ]
        except Exception:
            return []


def get_cart_recommendations_for_user(user_id: int, session: Session, top_k: int = 5):
    """Получить рекомендации для корзины с ML fallback."""
    try:
        recs = get_cart_recommendations_ml(user_id, session, top_k)
        return [
            {'type': rec['type'], 'product': convert_product_for_display(rec['product'], rec['type'], session)}
            for rec in recs
        ]
    except Exception:
        try:
            recs = algo_cart_recommendations(user_id, session, top_k)
            return [
                {'type': rec['type'], 'product': convert_product_for_display(rec['product'], rec['type'], session)}
                for rec in recs
            ]
        except Exception:
            return []


def get_similar_products(item_type: str, item_id: int, session: Session, top_k: int = 5):
    """Получить похожие товары с ML fallback."""
    similar = []

    # Пробуем ML-подход
    try:
        similar = get_similar_items_ml(item_type, item_id, session, top_k)
    except Exception:
        pass

    # Если ML не вернул результаты, пробуем алгоритмический подход
    if not similar:
        try:
            similar = algo_similar_items(item_type, item_id, session, top_k)
        except Exception:
            pass

    return [convert_product_for_display(item, item_type, session) for item in similar]


# Главная страница
@web_router.get("/", response_class=HTMLResponse)
async def home(request: Request, session: Session = Depends(get_session)):
    cart_item_count = get_cart_item_count(current_user_id, session)
    recommended = []

    if current_user_id:
        recommended = get_recommendations_for_user(current_user_id, session)

    return templates.TemplateResponse("home.html", {
        "request": request,
        "cart_item_count": cart_item_count,
        "recommended": recommended,
        "current_user": {"id": current_user_id} if current_user_id else None
    })


# Страница материнских плат
@web_router.get("/motherboards", response_class=HTMLResponse)
async def list_motherboards(request: Request, session: Session = Depends(get_session)):
    motherboards_db = session.exec(select(Motherboard)).all()
    motherboards = [convert_product_for_display(mb, "motherboard", session) for mb in motherboards_db]
    cart_item_count = get_cart_item_count(current_user_id, session)

    return templates.TemplateResponse("products.html", {
        "request": request,
        "products": motherboards,
        "category_name": "Материнские платы",
        "product_type": "motherboard",
        "cart_item_count": cart_item_count,
        "current_user": {"id": current_user_id} if current_user_id else None
    })


# Страница процессоров
@web_router.get("/processors", response_class=HTMLResponse)
async def list_processors(request: Request, session: Session = Depends(get_session)):
    processors_db = session.exec(select(Processor)).all()
    processors = [convert_product_for_display(proc, "processor", session) for proc in processors_db]
    cart_item_count = get_cart_item_count(current_user_id, session)

    return templates.TemplateResponse("products.html", {
        "request": request,
        "products": processors,
        "category_name": "Процессоры",
        "product_type": "processor",
        "cart_item_count": cart_item_count,
        "current_user": {"id": current_user_id} if current_user_id else None
    })


# Страница видеокарт
@web_router.get("/graphics_cards", response_class=HTMLResponse)
async def list_graphics_cards(request: Request, session: Session = Depends(get_session)):
    graphics_cards_db = session.exec(select(GraphicsCard)).all()
    graphics_cards = [convert_product_for_display(gpu, "graphics_card", session) for gpu in graphics_cards_db]
    cart_item_count = get_cart_item_count(current_user_id, session)

    return templates.TemplateResponse("products.html", {
        "request": request,
        "products": graphics_cards,
        "category_name": "Видеокарты",
        "product_type": "graphics_card",
        "cart_item_count": cart_item_count,
        "current_user": {"id": current_user_id} if current_user_id else None
    })


# Страница компьютеров
@web_router.get("/computers", response_class=HTMLResponse)
async def list_computers(request: Request, session: Session = Depends(get_session)):
    computers_db = session.exec(
        select(Computer).options(
            selectinload(Computer.motherboard),
            selectinload(Computer.processor),
            selectinload(Computer.graphics_card)
        )
    ).all()
    computers = [convert_product_for_display(comp, "computer", session) for comp in computers_db]
    cart_item_count = get_cart_item_count(current_user_id, session)

    return templates.TemplateResponse("products.html", {
        "request": request,
        "products": computers,
        "category_name": "Готовые компьютеры",
        "product_type": "computer",
        "cart_item_count": cart_item_count,
        "current_user": {"id": current_user_id} if current_user_id else None
    })


# Детальная страница товара
@web_router.get("/{category}/{item_id}", response_class=HTMLResponse)
async def product_detail(category: str, item_id: int, request: Request, session: Session = Depends(get_session)):
    category_map = {
        'motherboards': {'model': Motherboard, 'singular': 'motherboard', 'singular_name': 'Материнская плата', 'plural_name': 'Материнские платы'},
        'processors': {'model': Processor, 'singular': 'processor', 'singular_name': 'Процессор', 'plural_name': 'Процессоры'},
        'graphics_cards': {'model': GraphicsCard, 'singular': 'graphics_card', 'singular_name': 'Видеокарта', 'plural_name': 'Видеокарты'},
        'computers': {'model': Computer, 'singular': 'computer', 'singular_name': 'Компьютер', 'plural_name': 'Готовые компьютеры'},
    }

    if category not in category_map:
        raise HTTPException(status_code=404, detail="Категория не найдена")

    info = category_map[category]
    product = session.get(info['model'], item_id)

    if not product:
        raise HTTPException(status_code=404, detail="Товар не найден")

    display = convert_product_for_display(product, info['singular'], session)

    # Получаем похожие товары
    similar_display = get_similar_products(info['singular'], item_id, session)

    cart_item_count = get_cart_item_count(current_user_id, session)

    # Добавляем взаимодействие 'view'
    if current_user_id:
        try:
            inter = UserInteraction(
                user_id=current_user_id,
                item_type=info['singular'],
                item_id=item_id,
                interaction_type='view',
                timestamp=datetime.now()
            )
            session.add(inter)
            session.commit()
            session.refresh(inter)
            print(f"[USER_ACTION] VIEW: user_id={current_user_id}, item_type={info['singular']}, item_id={item_id}, timestamp={inter.timestamp}")
        except Exception as e:
            print(f"[ERROR] Failed to save view interaction: {e}")
            session.rollback()
    else:
        print(f"[USER_ACTION] VIEW SKIPPED: no user logged in, item_id={item_id}")

    return templates.TemplateResponse("product.html", {
        "request": request,
        "product": display,
        "category_plural": info['plural_name'],
        "category_singular": info['singular_name'],
        "product_type": info['singular'],
        "similar_products": similar_display,
        "cart_item_count": cart_item_count,
        "current_user": {"id": current_user_id} if current_user_id else None
    })


# Страница корзины
@web_router.get("/cart", response_class=HTMLResponse)
async def view_cart(request: Request, session: Session = Depends(get_session)):
    if not current_user_id:
        return RedirectResponse(url="/web/login", status_code=303)

    # Рекомендации для корзины (только на основе add_to_cart и purchase)
    recommended = get_cart_recommendations_for_user(current_user_id, session)
    
    cart = session.exec(select(Cart).where(Cart.user_id == current_user_id)).first()
    
    if not cart:
        return templates.TemplateResponse("cart.html", {
            "request": request,
            "cart_items": [],
            "total_items": 0,
            "subtotal": 0,
            "total_price": 0,
            "cart_item_count": 0,
            "recommended": recommended,
            "current_user": {"id": current_user_id}
        })
    
    # Получаем элементы корзины
    cart_items_db = session.exec(select(CartItem).where(CartItem.cart_id == cart.id)).all()
    
    # Получаем детали товаров в корзине
    cart_items = []
    total_price = 0
    total_items = 0
    
    for item in cart_items_db:
        product = None
        product_type = item.item_type
        if item.item_type == "motherboard":
            product = session.get(Motherboard, item.item_id)
        elif item.item_type == "processor":
            product = session.get(Processor, item.item_id)
        elif item.item_type == "graphics_card":
            product = session.get(GraphicsCard, item.item_id)
        elif item.item_type == "computer":
            product = session.get(Computer, item.item_id)
        
        if product:
            product_display = convert_product_for_display(product, product_type, session)
            cart_items.append({
                "id": item.id,
                "item_type": item.item_type,
                "quantity": item.quantity,
                "product": product_display,
                "item_price": item.price
            })
            total_price += item.price
            total_items += item.quantity
    
    return templates.TemplateResponse("cart.html", {
        "request": request,
        "cart_items": cart_items,
        "total_items": total_items,
        "subtotal": total_price,
        "total_price": total_price,
        "cart_item_count": total_items,
        "recommended": recommended,
        "current_user": {"id": current_user_id}
    })


# Добавление в корзину
@web_router.post("/cart/add")
async def add_to_cart_web(
        request: Request,
        item_type: str = Form(...),
        item_id: int = Form(...),
        quantity: int = Form(1),
        session: Session = Depends(get_session)
):
    if not current_user_id:
        return RedirectResponse(url="/web/login", status_code=303)
    
    # Получаем продукт
    product = None
    if item_type == "motherboard":
        product = session.get(Motherboard, item_id)
    elif item_type == "processor":
        product = session.get(Processor, item_id)
    elif item_type == "graphics_card":
        product = session.get(GraphicsCard, item_id)
    elif item_type == "computer":
        product = session.get(Computer, item_id)
    
    if not product:
        raise HTTPException(status_code=404, detail="Товар не найден")
    
    in_stock = getattr(product, 'in_stock', True)
    stock_qty = getattr(product, 'stock_quantity', 0)
    
    if not in_stock or stock_qty < quantity:
        raise HTTPException(status_code=400, detail="Недостаточно товара на складе")
    
    # Находим или создаем корзину
    cart = session.exec(select(Cart).where(Cart.user_id == current_user_id)).first()
    if not cart:
        cart = Cart(user_id=current_user_id)
        session.add(cart)
        session.commit()
        session.refresh(cart)
    
    # Проверяем, есть ли уже такой товар в корзине
    existing_item = session.exec(
        select(CartItem).where(
            CartItem.cart_id == cart.id,
            CartItem.item_type == item_type,
            CartItem.item_id == item_id
        )
    ).first()
    
    product_price = getattr(product, 'price', 0)
    if existing_item:
        existing_item.quantity += quantity
        existing_item.price = product_price * existing_item.quantity
    else:
        new_item = CartItem(
            cart_id=cart.id,
            item_type=item_type,
            item_id=item_id,
            quantity=quantity,
            price=product_price * quantity
        )
        session.add(new_item)
    
    # Обновляем общую стоимость корзины
    cart_items = session.exec(select(CartItem).where(CartItem.cart_id == cart.id)).all()
    cart.total_price = sum(item.price for item in cart_items)
    cart.item_count = sum(item.quantity for item in cart_items)
    
    # Добавляем взаимодействие 'add_to_cart'
    inter = UserInteraction(
        user_id=current_user_id,
        item_type=item_type,
        item_id=item_id,
        interaction_type='add_to_cart',
        timestamp=datetime.now()
    )
    session.add(inter)
    session.commit()
    print(f"[USER_ACTION] ADD_TO_CART: user_id={current_user_id}, item_type={item_type}, item_id={item_id}, quantity={quantity}, timestamp={inter.timestamp}")
    
    # Перенаправляем обратно на страницу товаров
    redirect_url = f"/web/{item_type}s" if item_type != "graphics_card" else "/web/graphics_cards"
    return RedirectResponse(url=redirect_url, status_code=303)


# Обновление количества товара в корзине
@web_router.post("/cart/update/{cart_item_id}")
async def update_cart_item(
        cart_item_id: int,
        quantity: int = Form(...),
        session: Session = Depends(get_session)
):
    if not current_user_id:
        return RedirectResponse(url="/web/login", status_code=303)
    
    cart_item = session.get(CartItem, cart_item_id)
    if not cart_item:
        raise HTTPException(status_code=404, detail="Элемент корзины не найден")
    
    # Проверяем, принадлежит ли элемент корзины текущему пользователю
    cart = session.get(Cart, cart_item.cart_id)
    if not cart or cart.user_id != current_user_id:
        raise HTTPException(status_code=403, detail="Доступ запрещен")
    
    # Получаем продукт для проверки наличия
    product = None
    if cart_item.item_type == "motherboard":
        product = session.get(Motherboard, cart_item.item_id)
    elif cart_item.item_type == "processor":
        product = session.get(Processor, cart_item.item_id)
    elif cart_item.item_type == "graphics_card":
        product = session.get(GraphicsCard, cart_item.item_id)
    elif cart_item.item_type == "computer":
        product = session.get(Computer, cart_item.item_id)
    
    if not product:
        raise HTTPException(status_code=404, detail="Товар не найден")
    
    stock_qty = getattr(product, 'stock_quantity', 0)
    if stock_qty < quantity:
        raise HTTPException(status_code=400, detail="Недостаточно товара на складе")
    
    cart_item.quantity = quantity
    cart_item.price = (getattr(product, 'price', 0)) * quantity
    
    # Обновляем корзину
    cart_items = session.exec(select(CartItem).where(CartItem.cart_id == cart.id)).all()
    cart.total_price = sum(item.price for item in cart_items)
    cart.item_count = sum(item.quantity for item in cart_items)
    session.commit()
    
    return RedirectResponse(url="/web/cart", status_code=303)


# Удаление товара из корзины
@web_router.post("/cart/remove/{cart_item_id}")
async def remove_from_cart(cart_item_id: int, session: Session = Depends(get_session)):
    if not current_user_id:
        return RedirectResponse(url="/web/login", status_code=303)
    
    cart_item = session.get(CartItem, cart_item_id)
    if not cart_item:
        raise HTTPException(status_code=404, detail="Элемент корзины не найден")
    
    cart = session.get(Cart, cart_item.cart_id)
    session.delete(cart_item)
    session.commit()
    
    if cart:
        cart_items = session.exec(select(CartItem).where(CartItem.cart_id == cart.id)).all()
        cart.total_price = sum(item.price for item in cart_items)
        cart.item_count = sum(item.quantity for item in cart_items)
        session.commit()
    
    return RedirectResponse(url="/web/cart", status_code=303)


# Очистка корзины
@web_router.post("/cart/clear")
async def clear_cart(session: Session = Depends(get_session)):
    if not current_user_id:
        return RedirectResponse(url="/web/login", status_code=303)
    
    cart = session.exec(select(Cart).where(Cart.user_id == current_user_id)).first()
    if not cart:
        return RedirectResponse(url="/web/cart", status_code=303)
    
    # Удаляем все элементы корзины
    cart_items = session.exec(select(CartItem).where(CartItem.cart_id == cart.id)).all()
    for item in cart_items:
        session.delete(item)
    
    cart.total_price = 0
    cart.item_count = 0
    session.commit()
    
    return RedirectResponse(url="/web/cart", status_code=303)


# Оформление заказа
@web_router.post("/cart/checkout")
async def checkout_web(session: Session = Depends(get_session)):
    print(f"[USER_ACTION] CHECKOUT STARTED: current_user_id={current_user_id}")
    
    if not current_user_id:
        print(f"[USER_ACTION] CHECKOUT FAILED: no user logged in, redirecting to login")
        return RedirectResponse(url="/web/login", status_code=303)
    
    # Загружаем корзину
    cart = session.exec(select(Cart).where(Cart.user_id == current_user_id)).first()
    print(f"[USER_ACTION] CHECKOUT: Cart found={cart is not None}")
    
    if not cart:
        print(f"[USER_ACTION] CHECKOUT FAILED: Cart not found, redirecting")
        return RedirectResponse(url="/web/cart", status_code=303)
    
    # Загружаем элементы корзины отдельно
    cart_items = session.exec(select(CartItem).where(CartItem.cart_id == cart.id)).all()
    print(f"[USER_ACTION] CHECKOUT: Cart items count={len(cart_items)}")
    
    if not cart_items:
        print(f"[USER_ACTION] CHECKOUT FAILED: Cart is empty, redirecting")
        return RedirectResponse(url="/web/cart", status_code=303)
    
    # Проверяем наличие всех товаров
    for item in cart_items:
        if item.item_type == "motherboard":
            product = session.get(Motherboard, item.item_id)
        elif item.item_type == "processor":
            product = session.get(Processor, item.item_id)
        elif item.item_type == "graphics_card":
            product = session.get(GraphicsCard, item.item_id)
        elif item.item_type == "computer":
            product = session.get(Computer, item.item_id)
        
        if not product:
            return RedirectResponse(url="/web/cart?error=Товар не найден", status_code=303)
        
        stock_qty = getattr(product, 'stock_quantity', 0)
        if stock_qty < item.quantity:
            product_name = getattr(product, 'name', 'Неизвестный товар')
            return RedirectResponse(
                url=f"/web/cart?error=Недостаточно товара '{product_name}' на складе. Доступно: {stock_qty}",
                status_code=303
            )
    
    # Списываем товары со склада
    for item in cart_items:
        if item.item_type == "motherboard":
            product = session.get(Motherboard, item.item_id)
        elif item.item_type == "processor":
            product = session.get(Processor, item.item_id)
        elif item.item_type == "graphics_card":
            product = session.get(GraphicsCard, item.item_id)
        elif item.item_type == "computer":
            product = session.get(Computer, item.item_id)
        
        if product:
            current_stock = getattr(product, 'stock_quantity', 0)
            product.stock_quantity = current_stock - item.quantity
            if product.stock_quantity <= 0:
                product.in_stock = False
            session.add(product)
    
    session.commit()  # Сохраняем изменения stock_quantity
    
    # Добавляем взаимодействия 'purchase'
    try:
        for item in cart_items:
            inter = UserInteraction(
                user_id=current_user_id,
                item_type=item.item_type,
                item_id=item.item_id,
                interaction_type='purchase',
                timestamp=datetime.now()
            )
            session.add(inter)
        session.commit()
        for item in cart_items:
            print(f"[USER_ACTION] PURCHASE: user_id={current_user_id}, item_type={item.item_type}, item_id={item.item_id}, quantity={item.quantity}, timestamp={datetime.now()}")
        print(f"[USER_ACTION] PURCHASE COMPLETE: user_id={current_user_id}, total_items={len(cart_items)}, total_price={cart.total_price}")
    except Exception as e:
        print(f"[ERROR] Failed to save purchase interactions: {e}")
        session.rollback()
    
    # Очищаем корзину
    for item in cart_items:
        session.delete(item)
    cart.total_price = 0
    cart.item_count = 0
    session.commit()
    
    return RedirectResponse(url="/web/cart?message=Заказ оформлен успешно", status_code=303)


# Страница входа
@web_router.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    return templates.TemplateResponse("login.html", {
        "request": request,
        "current_user": None
    })


@web_router.post("/login")
async def login(
        email: str = Form(...),
        password: str = Form(...),
        session: Session = Depends(get_session)
):
    global current_user_id
    user = session.exec(select(User).where(User.email == email)).first()
    
    if not user or user.password != password:
        return RedirectResponse(url="/web/login?error=Неверный email или пароль", status_code=303)
    
    current_user_id = user.id
    return RedirectResponse(url="/web", status_code=303)


# Страница регистрации
@web_router.get("/signup", response_class=HTMLResponse)
async def signup_page(request: Request):
    return templates.TemplateResponse("signup.html", {
        "request": request,
        "current_user": None,
        "error": None
    })


@web_router.post("/signup")
async def signup(
        email: str = Form(...),
        username: str = Form(...),
        full_name: str = Form(None),
        password: str = Form(...),
        confirm_password: str = Form(...),
        session: Session = Depends(get_session)
):
    # Проверяем совпадение паролей
    if password != confirm_password:
        return templates.TemplateResponse("signup.html", {
            "request": Request,
            "current_user": None,
            "error": "Пароли не совпадают"
        })
    
    # Проверяем длину пароля
    if len(password) < 6:
        return templates.TemplateResponse("signup.html", {
            "request": Request,
            "current_user": None,
            "error": "Пароль должен быть не менее 6 символов"
        })
    
    # Проверяем, нет ли пользователя с таким email
    existing_user = session.exec(select(User).where(User.email == email)).first()
    if existing_user:
        return templates.TemplateResponse("signup.html", {
            "request": Request,
            "current_user": None,
            "error": "Пользователь с таким email уже существует"
        })
    
    # Проверяем, нет ли пользователя с таким username
    existing_username = session.exec(select(User).where(User.username == username)).first()
    if existing_username:
        return templates.TemplateResponse("signup.html", {
            "request": Request,
            "current_user": None,
            "error": "Пользователь с таким именем уже существует"
        })
    
    try:
        # Создаем нового пользователя
        new_user = User(
            email=email,
            username=username,
            full_name=full_name or username,
            password=password,
            is_active=True,
            is_admin=False
        )
        
        session.add(new_user)
        session.commit()
        session.refresh(new_user)
        
        # Автоматически логиним пользователя
        global current_user_id
        current_user_id = new_user.id
        
        # Перенаправляем на главную с сообщением
        return RedirectResponse(url="/web?message=Регистрация успешна!", status_code=303)
    
    except Exception as e:
        return templates.TemplateResponse("signup.html", {
            "request": Request,
            "current_user": None,
            "error": f"Ошибка при регистрации: {str(e)}"
        })


# Выход
@web_router.get("/logout")
async def logout():
    global current_user_id
    current_user_id = None
    return RedirectResponse(url="/web", status_code=303)
