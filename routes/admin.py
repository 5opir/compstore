# routes/admin.py
"""
Административная панель для управления магазином.
Включает веб-интерфейс и API endpoints.
"""
from fastapi import APIRouter, Request, Form, Depends, HTTPException, status
from fastapi.templating import Jinja2Templates
from fastapi.responses import RedirectResponse, HTMLResponse, JSONResponse
from sqlmodel import Session, select
from database.connection import get_session
from models.users import User
from models.processor import Processor
from models.motherboard import Motherboard
from models.graphics_card import GraphicsCard
from models.computer import Computer
from models.interaction import UserInteraction
from models.cart import Cart, CartItem
from services.analytics_service import (
    get_dashboard_summary,
    get_popular_items,
    get_sales_statistics,
    get_user_statistics,
    get_interaction_statistics,
    get_inventory_status,
    get_analytics_by_category
)
from services.ml_recommendation_service import train_model as train_ml_model
from datetime import datetime
import json

admin_router = APIRouter()
templates = Jinja2Templates(directory="templates")

# Глобальная переменная для хранения ID текущего админа
current_admin_user_id: Optional[int] = None


def check_admin(user: User) -> bool:
    """Проверить, является ли пользователь администратором."""
    return user and getattr(user, 'is_admin', False)


async def get_current_admin_or_redirect(session: Session) -> Optional[User]:
    """Получить текущего администратора или вернуть None."""
    global current_admin_user_id
    
    if not current_admin_user_id:
        return None
    
    # Получаем свежего пользователя из БД
    fresh_user = session.get(User, current_admin_user_id)
    if not fresh_user or not fresh_user.is_admin:
        current_admin_user_id = None
        return None
    
    return fresh_user


# === ВЕБ-МАРШРУТЫ ===

@admin_router.get("/admin/login", response_class=HTMLResponse)
async def admin_login_page(request: Request):
    """Страница входа для администратора."""
    return templates.TemplateResponse("admin_login.html", {
        "request": request,
        "error": None
    })


@admin_router.post("/admin/login")
async def admin_login(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
    session: Session = Depends(get_session)
):
    """Вход администратора."""
    global current_admin_user_id

    user = session.exec(select(User).where(User.email == email)).first()

    if not user or user.password != password:
        return templates.TemplateResponse("admin_login.html", {
            "request": request,
            "error": "Неверный email или пароль"
        })

    if not user.is_admin:
        return templates.TemplateResponse("admin_login.html", {
            "request": request,
            "error": "Доступ запрещён. Требуется права администратора."
        })

    current_admin_user_id = user.id
    return RedirectResponse(url="/web/admin/dashboard", status_code=303)


@admin_router.get("/admin/dashboard", response_class=HTMLResponse)
async def admin_dashboard(request: Request, session: Session = Depends(get_session)):
    """Главная панель администратора."""
    try:
        admin_user = await get_current_admin_or_redirect(session)
        if not admin_user:
            return RedirectResponse(url="/web/admin/login", status_code=303)

        summary = get_dashboard_summary(session)

        return templates.TemplateResponse("admin_dashboard.html", {
            "request": request,
            "current_user": admin_user,
            "summary": summary
        })
    except Exception as e:
        import traceback
        print(f"Dashboard error: {e}")
        print(traceback.format_exc())
        raise


@admin_router.get("/admin/users", response_class=HTMLResponse)
async def admin_users(request: Request, session: Session = Depends(get_session)):
    """Управление пользователями."""
    admin_user = await get_current_admin_or_redirect(session)
    if not admin_user:
        return RedirectResponse(url="/web/admin/login", status_code=303)

    users = session.exec(select(User)).all()

    return templates.TemplateResponse("admin_users.html", {
        "request": request,
        "current_user": admin_user,
        "users": users
    })


@admin_router.post("/admin/users/{user_id}/toggle-admin")
async def toggle_user_admin(
    user_id: int,
    session: Session = Depends(get_session)
):
    """Переключить статус администратора пользователя."""
    admin_user = await get_current_admin_or_redirect(session)
    if not admin_user:
        raise HTTPException(status_code=403, detail="Доступ запрещён")

    user = session.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")

    if user.id == admin_user.id:
        raise HTTPException(status_code=400, detail="Нельзя изменить свои права")

    user.is_admin = not user.is_admin
    session.add(user)
    session.commit()

    return RedirectResponse(url="/web/admin/users", status_code=303)


@admin_router.post("/admin/users/{user_id}/toggle-active")
async def toggle_user_active(
    user_id: int,
    session: Session = Depends(get_session)
):
    """Переключить статус активности пользователя."""
    admin_user = await get_current_admin_or_redirect(session)
    if not admin_user:
        raise HTTPException(status_code=403, detail="Доступ запрещён")

    user = session.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")

    user.is_active = not user.is_active
    session.add(user)
    session.commit()

    return RedirectResponse(url="/web/admin/users", status_code=303)


@admin_router.post("/admin/users/{user_id}/delete")
async def delete_user(
    user_id: int,
    session: Session = Depends(get_session)
):
    """Удалить пользователя."""
    admin_user = await get_current_admin_or_redirect(session)
    if not admin_user:
        raise HTTPException(status_code=403, detail="Доступ запрещён")

    user = session.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")

    if user.id == admin_user.id:
        raise HTTPException(status_code=400, detail="Нельзя удалить себя")

    session.delete(user)
    session.commit()

    return RedirectResponse(url="/web/admin/users", status_code=303)


@admin_router.get("/admin/products", response_class=HTMLResponse)
async def admin_products(request: Request, session: Session = Depends(get_session)):
    """Управление товарами."""
    admin_user = await get_current_admin_or_redirect(session)
    if not admin_user:
        return RedirectResponse(url="/web/admin/login", status_code=303)

    processors = session.exec(select(Processor)).all()
    motherboards = session.exec(select(Motherboard)).all()
    graphics_cards = session.exec(select(GraphicsCard)).all()
    computers = session.exec(select(Computer)).all()

    return templates.TemplateResponse("admin_products.html", {
        "request": request,
        "current_user": admin_user,
        "processors": processors,
        "motherboards": motherboards,
        "graphics_cards": graphics_cards,
        "computers": computers
    })


@admin_router.get("/admin/products/{product_type}/{product_id}", response_class=HTMLResponse)
async def admin_edit_product(
    product_type: str,
    product_id: int,
    request: Request,
    session: Session = Depends(get_session)
):
    """Редактирование товара."""
    admin_user = await get_current_admin_or_redirect(session)
    if not admin_user:
        return RedirectResponse(url="/web/admin/login", status_code=303)

    model_map = {
        'processor': Processor,
        'motherboard': Motherboard,
        'graphics_card': GraphicsCard,
        'computer': Computer
    }

    if product_type not in model_map:
        raise HTTPException(status_code=404, detail="Тип товара не найден")

    product = session.get(model_map[product_type], product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Товар не найден")

    # Получаем спецификации как JSON
    specs = {}
    if hasattr(product, 'specifications') and product.specifications:
        try:
            specs = json.loads(product.specifications)
        except:
            pass

    return templates.TemplateResponse("admin_product_edit.html", {
        "request": request,
        "current_user": admin_user,
        "product": product,
        "product_type": product_type,
        "specifications": specs
    })


@admin_router.post("/admin/products/{product_type}/{product_id}/update")
async def admin_update_product(
    product_type: str,
    product_id: int,
    request: Request,
    session: Session = Depends(get_session)
):
    """Обновление товара."""
    admin_user = await get_current_admin_or_redirect(session)
    if not admin_user:
        raise HTTPException(status_code=403, detail="Доступ запрещён")

    model_map = {
        'processor': Processor,
        'motherboard': Motherboard,
        'graphics_card': GraphicsCard,
        'computer': Computer
    }

    if product_type not in model_map:
        raise HTTPException(status_code=404, detail="Тип товара не найден")

    product = session.get(model_map[product_type], product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Товар не найден")

    form = await request.form()

    # Обновляем основные поля
    for field in ['name', 'brand', 'socket', 'chipset', 'form_factor', 'case']:
        if field in form and hasattr(product, field):
            setattr(product, field, form[field])

    # Обновляем числовые поля
    numeric_fields = [
        'cores', 'threads', 'base_clock', 'boost_clock', 'cache', 'tdp',
        'memory_slots', 'max_memory', 'memory_size', 'core_clock',
        'power_consumption', 'length', 'ram_size', 'storage_size',
        'power_supply', 'price', 'stock_quantity'
    ]

    for field in numeric_fields:
        if field in form and hasattr(product, field):
            try:
                value = float(form[field]) if form[field] else 0
                if field in ['cores', 'threads', 'cache', 'tdp', 'memory_slots',
                            'max_memory', 'memory_size', 'power_consumption',
                            'ram_size', 'storage_size', 'power_supply', 'stock_quantity']:
                    value = int(value)
                setattr(product, field, value)
            except ValueError:
                pass

    # Обновляем булевы поля
    if 'in_stock' in form:
        product.in_stock = form['in_stock'] == 'on'
    else:
        product.in_stock = False

    # Обновляем specifications
    specs = {}
    for key in ['architecture', 'pcie', 'ray_tracing', 'os']:
        if key in form and form[key]:
            specs[key] = form[key]

    if specs:
        product.specifications = json.dumps(specs)

    session.add(product)
    session.commit()

    return RedirectResponse(url="/web/admin/products", status_code=303)


@admin_router.get("/admin/analytics", response_class=HTMLResponse)
async def admin_analytics(request: Request, session: Session = Depends(get_session)):
    """Аналитика и статистика."""
    admin_user = await get_current_admin_or_redirect(session)
    if not admin_user:
        return RedirectResponse(url="/web/admin/login", status_code=303)

    sales_stats = get_sales_statistics(session, days=30)
    user_stats = get_user_statistics(session)
    interaction_stats = get_interaction_statistics(session, days=7)
    inventory_stats = get_inventory_status(session)
    popular_items = get_popular_items(session, limit=10, days=30)
    category_analytics = get_analytics_by_category(session, days=30)

    return templates.TemplateResponse("admin_analytics.html", {
        "request": request,
        "current_user": admin_user,
        "sales_stats": sales_stats,
        "user_stats": user_stats,
        "interaction_stats": interaction_stats,
        "inventory_stats": inventory_stats,
        "popular_items": popular_items,
        "category_analytics": category_analytics
    })


@admin_router.get("/admin/ml", response_class=HTMLResponse)
async def admin_ml(request: Request, session: Session = Depends(get_session)):
    """Управление ML-моделью."""
    admin_user = await get_current_admin_or_redirect(session)
    if not admin_user:
        return RedirectResponse(url="/web/admin/login", status_code=303)

    # Проверяем статус модели
    import os
    from services.ml_recommendation_service import (
        USER_EMB_PATH, ITEM_EMB_PATH, CATEGORY_EMB_PATH, MAPS_PATH
    )

    ml_trained = all([
        os.path.exists(USER_EMB_PATH),
        os.path.exists(ITEM_EMB_PATH),
        os.path.exists(CATEGORY_EMB_PATH),
        os.path.exists(MAPS_PATH)
    ])

    return templates.TemplateResponse("admin_ml.html", {
        "request": request,
        "current_user": admin_user,
        "ml_trained": ml_trained
    })


@admin_router.post("/admin/ml/train")
async def admin_ml_train(
    request: Request,
    session: Session = Depends(get_session)
):
    """Обучение ML-модели."""
    admin_user = await get_current_admin_or_redirect(session)
    if not admin_user:
        raise HTTPException(status_code=403, detail="Доступ запрещён")

    try:
        result = train_ml_model(session, emb_dim=32, epochs=100, lr=0.01)
        return templates.TemplateResponse("admin_ml.html", {
            "request": request,
            "current_user": admin_user,
            "ml_trained": True,
            "train_result": result
        })
    except Exception as e:
        return templates.TemplateResponse("admin_ml.html", {
            "request": request,
            "current_user": admin_user,
            "ml_trained": False,
            "error": str(e)
        })


@admin_router.get("/admin/logout")
async def admin_logout():
    """Выход администратора."""
    global current_admin_user_id
    current_admin_user_id = None
    return RedirectResponse(url="/web/admin/login", status_code=303)
