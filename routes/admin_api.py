# routes/admin_api.py
"""
API endpoints для административной панели.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select
from database.connection import get_session
from models.users import User
from models.processor import Processor
from models.motherboard import Motherboard
from models.graphics_card import GraphicsCard
from models.computer import Computer
from models.interaction import UserInteraction
from models.rating import UserItemRating
from services.analytics_service import (
    get_dashboard_summary,
    get_popular_items,
    get_sales_statistics,
    get_user_statistics,
    get_interaction_statistics,
    get_inventory_status,
    get_analytics_by_category
)
from services.ml_recommendation_service import (
    train_model as train_ml_model,
    get_personal_recommendations_ml,
    get_cart_recommendations_ml,
    get_similar_items_ml,
    convert_product_for_display
)
from datetime import datetime
import os
from services.ml_recommendation_service import (
    USER_EMB_PATH, ITEM_EMB_PATH, CATEGORY_EMB_PATH, MAPS_PATH
)

admin_api_router = APIRouter(prefix="/api/admin", tags=["Admin API"])

# Глобальная переменная для текущего админа (импортируется из admin.py)
# Используем позднее связывание для избежания циклического импорта
def get_current_admin_user():
    from routes.admin import current_admin_user_id, check_admin
    return current_admin_user_id, check_admin


@admin_api_router.get("/summary")
async def api_get_summary(session: Session = Depends(get_session)):
    """Получить сводку для дашборда."""
    current_admin_user_id, check_admin = get_current_admin_user()
    if not current_admin_user_id:
        raise HTTPException(status_code=403, detail="Доступ запрещён")
    
    user = session.get(User, current_admin_user_id)
    if not user or not check_admin(user):
        raise HTTPException(status_code=403, detail="Доступ запрещён")

    return get_dashboard_summary(session)


@admin_api_router.get("/analytics/sales")
async def api_get_sales_analytics(
    days: int = 30,
    session: Session = Depends(get_session)
):
    """Получить статистику продаж."""
    current_admin_user_id, check_admin = get_current_admin_user()
    if not current_admin_user_id:
        raise HTTPException(status_code=403, detail="Доступ запрещён")
    
    user = session.get(User, current_admin_user_id)
    if not user or not check_admin(user):
        raise HTTPException(status_code=403, detail="Доступ запрещён")

    return get_sales_statistics(session, days=days)


@admin_api_router.get("/analytics/users")
async def api_get_user_analytics(session: Session = Depends(get_session)):
    """Получить статистику пользователей."""
    current_admin_user_id, check_admin = get_current_admin_user()
    if not current_admin_user_id:
        raise HTTPException(status_code=403, detail="Доступ запрещён")
    
    user = session.get(User, current_admin_user_id)
    if not user or not check_admin(user):
        raise HTTPException(status_code=403, detail="Доступ запрещён")

    return get_user_statistics(session)


@admin_api_router.get("/analytics/popular")
async def api_get_popular_items(
    limit: int = 10,
    days: int = 30,
    session: Session = Depends(get_session)
):
    """Получить популярные товары."""
    current_admin_user_id, check_admin = get_current_admin_user()
    if not current_admin_user_id:
        raise HTTPException(status_code=403, detail="Доступ запрещён")
    
    user = session.get(User, current_admin_user_id)
    if not user or not check_admin(user):
        raise HTTPException(status_code=403, detail="Доступ запрещён")

    return get_popular_items(session, limit=limit, days=days)


@admin_api_router.get("/analytics/inventory")
async def api_get_inventory(session: Session = Depends(get_session)):
    """Получить статус запасов."""
    current_admin_user_id, check_admin = get_current_admin_user()
    if not current_admin_user_id:
        raise HTTPException(status_code=403, detail="Доступ запрещён")
    
    user = session.get(User, current_admin_user_id)
    if not user or not check_admin(user):
        raise HTTPException(status_code=403, detail="Доступ запрещён")

    return get_inventory_status(session)


@admin_api_router.get("/analytics/category")
async def api_get_category_analytics(
    days: int = 30,
    session: Session = Depends(get_session)
):
    """Получить аналитику по категориям."""
    current_admin_user_id, check_admin = get_current_admin_user()
    if not current_admin_user_id:
        raise HTTPException(status_code=403, detail="Доступ запрещён")
    
    user = session.get(User, current_admin_user_id)
    if not user or not check_admin(user):
        raise HTTPException(status_code=403, detail="Доступ запрещён")

    return get_analytics_by_category(session, days=days)


@admin_api_router.post("/ml/train")
async def api_train_ml(session: Session = Depends(get_session)):
    """Обучить ML-модель."""
    current_admin_user_id, check_admin = get_current_admin_user()
    if not current_admin_user_id:
        raise HTTPException(status_code=403, detail="Доступ запрещён")
    
    user = session.get(User, current_admin_user_id)
    if not user or not check_admin(user):
        raise HTTPException(status_code=403, detail="Доступ запрещён")

    try:
        result = train_ml_model(session, emb_dim=32, epochs=100, lr=0.01)
        return {
            "success": True,
            "message": result['message'],
            "details": {
                "users": result['users'],
                "items_per_category": result['items_per_category'],
                "total_items": result['total_items'],
                "train_samples": result['train_samples'],
                "final_loss": round(result['final_loss'], 4),
                "emb_dim": result['emb_dim']
            }
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка обучения: {str(e)}")


@admin_api_router.get("/ml/status")
async def api_ml_status(session: Session = Depends(get_session)):
    """Получить статус ML-модели."""
    current_admin_user_id, check_admin = get_current_admin_user()
    if not current_admin_user_id:
        raise HTTPException(status_code=403, detail="Доступ запрещён")
    
    user = session.get(User, current_admin_user_id)
    if not user or not check_admin(user):
        raise HTTPException(status_code=403, detail="Доступ запрещён")

    ml_trained = all([
        os.path.exists(USER_EMB_PATH),
        os.path.exists(ITEM_EMB_PATH),
        os.path.exists(CATEGORY_EMB_PATH),
        os.path.exists(MAPS_PATH)
    ])

    interactions_count = len(session.exec(select(UserInteraction)).all())
    ratings_count = len(session.exec(select(UserItemRating)).all())
    user_count = len(session.exec(select(UserItemRating.user_id).distinct()).all()) if ratings_count > 0 else 0
    
    items_per_category = {}
    for cat_name, model in [('processor', Processor), ('motherboard', Motherboard), 
                            ('graphics_card', GraphicsCard), ('computer', Computer)]:
        items_per_category[cat_name] = len(session.exec(select(model.id)).all())

    return {
        "ml_trained": ml_trained,
        "model_files": {
            "user_emb": os.path.exists(USER_EMB_PATH),
            "item_emb": os.path.exists(ITEM_EMB_PATH),
            "category_emb": os.path.exists(CATEGORY_EMB_PATH),
            "maps": os.path.exists(MAPS_PATH)
        },
        "data_stats": {
            "total_interactions": interactions_count,
            "total_ratings": ratings_count,
            "unique_users": user_count,
            "items_per_category": items_per_category
        }
    }


@admin_api_router.get("/ml/recommendations/personal/{user_id}")
async def api_get_personal_recommendations(
    user_id: int,
    top_k: int = 5,
    session: Session = Depends(get_session)
):
    """Получить персональные рекомендации для пользователя."""
    current_admin_user_id, check_admin = get_current_admin_user()
    if not current_admin_user_id:
        raise HTTPException(status_code=403, detail="Доступ запрещён")
    
    user = session.get(User, current_admin_user_id)
    if not user or not check_admin(user):
        raise HTTPException(status_code=403, detail="Доступ запрещён")

    try:
        recommendations = get_personal_recommendations_ml(user_id, session, top_k)
        
        result = []
        for rec in recommendations:
            result.append({
                'type': rec['type'],
                'product': convert_product_for_display(rec['product'], rec['type'], session),
                'score': round(rec['score'], 4)
            })
        
        return {"recommendations": result, "method": "ml"}
    except Exception as e:
        return {"recommendations": [], "method": "none", "error": str(e)}


@admin_api_router.get("/ml/recommendations/cart/{user_id}")
async def api_get_cart_recommendations(
    user_id: int,
    top_k: int = 5,
    session: Session = Depends(get_session)
):
    """Получить рекомендации для корзины пользователя."""
    current_admin_user_id, check_admin = get_current_admin_user()
    if not current_admin_user_id:
        raise HTTPException(status_code=403, detail="Доступ запрещён")
    
    user = session.get(User, current_admin_user_id)
    if not user or not check_admin(user):
        raise HTTPException(status_code=403, detail="Доступ запрещён")

    try:
        recommendations = get_cart_recommendations_ml(user_id, session, top_k)
        
        result = []
        for rec in recommendations:
            result.append({
                'type': rec['type'],
                'product': convert_product_for_display(rec['product'], rec['type'], session),
                'score': round(rec['score'], 4)
            })
        
        return {"recommendations": result, "method": "ml"}
    except Exception as e:
        return {"recommendations": [], "method": "none", "error": str(e)}


@admin_api_router.get("/ml/similar/{item_type}/{item_id}")
async def api_get_similar_items(
    item_type: str,
    item_id: int,
    top_k: int = 5,
    session: Session = Depends(get_session)
):
    """Получить похожие товары."""
    current_admin_user_id, check_admin = get_current_admin_user()
    if not current_admin_user_id:
        raise HTTPException(status_code=403, detail="Доступ запрещён")
    
    user = session.get(User, current_admin_user_id)
    if not user or not check_admin(user):
        raise HTTPException(status_code=403, detail="Доступ запрещён")

    try:
        similar = get_similar_items_ml(item_type, item_id, session, top_k)
        result = [convert_product_for_display(item, item_type, session) for item in similar]
        
        return {"similar_items": result, "method": "ml"}
    except Exception as e:
        return {"similar_items": [], "method": "none", "error": str(e)}
