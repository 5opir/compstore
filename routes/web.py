# Updated routes/web.py with recommendations integrated
from fastapi import APIRouter, Request, Form, Depends, HTTPException
from fastapi.templating import Jinja2Templates
from fastapi.responses import RedirectResponse, HTMLResponse
from sqlmodel import Session, select
from database.connection import get_session
from models.motherboard import Motherboard
from models.processor import Processor
from models.graphics_card import GraphicsCard
from models.computer import Computer
from models.cart import Cart, CartItem
from models.users import User
import json
from ml_system import MLDataManager  # Import ML manager

# Создание веб-маршрута
web_router = APIRouter()
templates = Jinja2Templates(directory="templates")
# Переменная для хранения текущего пользователя
current_user_id = None

def convert_product_for_display(product, product_type):
    # Конвертация продукта из базы данных в формат для отображения
    result = {
        "id": product.id,
        "name": product.name,
        "price": getattr(product, 'price', 0.0),
        "in_stock": getattr(product, 'in_stock', True),
        "stock_quantity": getattr(product, 'stock_quantity', 0),
        "image_url": getattr(product, 'image_url', ''),
        "description": getattr(product, 'description', '')
    }
    # Общие атрибуты
    if hasattr(product, 'brand'):
        result["brand"] = product.brand
    # Специфичные атрибуты по типам товаров
    if product_type == "motherboard":
        for attr in ['chipset', 'socket', 'form_factor', 'memory_slots', 'max_memory']:
            if hasattr(product, attr):
                result[attr] = getattr(product, attr)
    elif product_type == "processor":
        for attr in ['socket', 'cores', 'threads', 'base_clock', 'boost_clock', 'cache', 'tdp']:
            if hasattr(product, attr):
                result[attr] = getattr(product, attr)
    elif product_type == "graphics_card":
        for attr in ['memory_size', 'memory_type', 'core_clock', 'boost_clock',
                     'power_consumption', 'length']:
            if hasattr(product, attr):
                result[attr] = getattr(product, attr)
    elif product_type == "computer":
        for attr in ['description', 'motherboard_id', 'processor_id', 'graphics_card_id',
                     'ram_size', 'storage_size', 'power_supply', 'case']:
            if hasattr(product, attr):
                result[attr] = getattr(product, attr)
    if hasattr(product, 'specifications') and product.specifications and product.specifications != "string":
        try:
            result["specifications"] = json.loads(product.specifications)
        except:
            result["specifications"] = {}
    else:
        result["specifications"] = {}
    return result

# Главная страница с рекомендациями
@web_router.get("/", response_class=HTMLResponse)
async def home(request: Request, session: Session = Depends(get_session)):
    cart_item_count = 0
    recommendations = []
    if current_user_id:
        cart = session.exec(select(Cart).where(Cart.user_id == current_user_id)).first()
        if cart:
            cart_item_count = cart.item_count

        # Получаем рекомендации
        ml_manager = MLDataManager()
        rec_tuples = ml_manager.get_user_recommendations(current_user_id, top_n=6)
        for item_id, item_type in rec_tuples:
            product = None
            if item_type == "motherboard":
                product = session.get(Motherboard, item_id)
            elif item_type == "processor":
                product = session.get(Processor, item_id)
            elif item_type == "graphics_card":
                product = session.get(GraphicsCard, item_id)
            elif item_type == "computer":
                product = session.get(Computer, item_id)
            if product:
                recommendations.append(convert_product_for_display(product, item_type))

    return templates.TemplateResponse("home.html", {
        "request": request,
        "cart_item_count": cart_item_count,
        "current_user": {"id": current_user_id} if current_user_id else None,
        "recommendations": recommendations,
        "product_type": "recommendation"  # Для шаблона, чтобы знать тип
    })

# Страница материнских плат
@web_router.get("/motherboards", response_class=HTMLResponse)
async def list_motherboards(request: Request, session: Session = Depends(get_session)):
    motherboards_db = session.exec(select(Motherboard)).all()
    # Конвертируем для отображения
    motherboards = []
    for mb in motherboards_db:
        motherboards.append(convert_product_for_display(mb, "motherboard"))
    cart_item_count = 0
    if current_user_id:
        cart = session.exec(select(Cart).where(Cart.user_id == current_user_id)).first()
        if cart:
            cart_item_count = cart.item_count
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
    processors = []
    for proc in processors_db:
        processors.append(convert_product_for_display(proc, "processor"))
    cart_item_count = 0
    if current_user_id:
        cart = session.exec(select(Cart).where(Cart.user_id == current_user_id)).first()
        if cart:
            cart_item_count = cart.item_count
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

    graphics_cards = []
    for gpu in graphics_cards_db:
        graphics_cards.append(convert_product_for_display(gpu, "graphics_card"))

    cart_item_count = 0
    if current_user_id:
        cart = session.exec(select(Cart).where(Cart.user_id == current_user_id)).first()
        if cart:
            cart_item_count = cart.item_count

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
    computers_db = session.exec(select(Computer)).all()

    computers = []
    for comp in computers_db:
        computers.append(convert_product_for_display(comp, "computer"))

    cart_item_count = 0
    if current_user_id:
        cart = session.exec(select(Cart).where(Cart.user_id == current_user_id)).first()
        if cart:
            cart_item_count = cart.item_count

    return templates.TemplateResponse("products.html", {
        "request": request,
        "products": computers,
        "category_name": "Готовые компьютеры",
        "product_type": "computer",
        "cart_item_count": cart_item_count,
        "current_user": {"id": current_user_id} if current_user_id else None
    })


# Страница корзины с рекомендациями
@web_router.get("/cart", response_class=HTMLResponse)
async def view_cart(request: Request, session: Session = Depends(get_session)):
    if not current_user_id:
        return RedirectResponse(url="/web/login", status_code=303)
    cart = session.exec(select(Cart).where(Cart.user_id == current_user_id)).first()
    if not cart:
        return templates.TemplateResponse("cart.html", {
            "request": request,
            "cart_items": [],
            "total_items": 0,
            "subtotal": 0,
            "total_price": 0,
            "cart_item_count": 0,
            "current_user": {"id": current_user_id},
            "recommendations": []
        })
    # Получаем детали товаров в корзине
    cart_items = []
    total_price = 0
    total_items = 0
    for item in cart.items:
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
            product_display = convert_product_for_display(product, product_type)
            cart_items.append({
                "id": item.id,
                "item_type": item.item_type,
                "quantity": item.quantity,
                "product": product_display,
                "item_price": item.price
            })
            total_price += item.price
            total_items += item.quantity

    # Получаем рекомендации для корзины
    recommendations = []
    if cart_items:
        ml_manager = MLDataManager()
        rec_tuples = ml_manager.get_cart_recommendations(cart_items, top_n=6)
        for item_id, item_type in rec_tuples:
            product = None
            if item_type == "motherboard":
                product = session.get(Motherboard, item_id)
            elif item_type == "processor":
                product = session.get(Processor, item_id)
            elif item_type == "graphics_card":
                product = session.get(GraphicsCard, item_id)
            elif item_type == "computer":
                product = session.get(Computer, item_id)
            if product:
                recommendations.append(convert_product_for_display(product, item_type))

    return templates.TemplateResponse("cart.html", {
        "request": request,
        "cart_items": cart_items,
        "total_items": total_items,
        "subtotal": total_price,
        "total_price": total_price,
        "cart_item_count": total_items,
        "current_user": {"id": current_user_id},
        "recommendations": recommendations,
        "product_type": "recommendation"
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
    cart.total_price = sum(item.price for item in cart.items)
    cart.item_count = sum(item.quantity for item in cart.items)

    session.commit()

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
    cart.total_price = sum(item.price for item in cart.items)
    cart.item_count = sum(item.quantity for item in cart.items)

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
        cart.total_price = sum(item.price for item in cart.items)
        cart.item_count = sum(item.quantity for item in cart.items)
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
    for item in cart.items:
        session.delete(item)

    cart.total_price = 0
    cart.item_count = 0
    session.commit()

    return RedirectResponse(url="/web/cart", status_code=303)


# Оформление заказа
@web_router.post("/cart/checkout")
async def checkout_web(session: Session = Depends(get_session)):
    if not current_user_id:
        return RedirectResponse(url="/web/login", status_code=303)

    cart = session.exec(select(Cart).where(Cart.user_id == current_user_id)).first()
    if not cart or not cart.items:
        return RedirectResponse(url="/web/cart", status_code=303)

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
            return RedirectResponse(url="/web/cart?error=Товар не найден", status_code=303)

        stock_qty = getattr(product, 'stock_quantity', 0)
        if stock_qty < item.quantity:
            product_name = getattr(product, 'name', 'Неизвестный товар')
            return RedirectResponse(
                url=f"/web/cart?error=Недостаточно товара '{product_name}' на складе. Доступно: {stock_qty}",
                status_code=303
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
            current_stock = getattr(product, 'stock_quantity', 0)
            product.stock_quantity = current_stock - item.quantity
            if product.stock_quantity <= 0:
                product.in_stock = False

    # Очищаем корзину
    for item in cart.items:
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
            password=password,  # В реальном приложении нужно хэшировать!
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