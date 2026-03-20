from fastapi import APIRouter, HTTPException, Depends, BackgroundTasks
from sqlmodel import Session, select
from database.connection import get_session
from models.interaction import UserInteraction
from models.rating import UserItemRating
from services.ml_recommendation_service import (
    train_model as train_ml_model,
    get_personal_recommendations_ml,
    get_cart_recommendations_ml,
    get_similar_items_ml,
    convert_product_for_display
)
from services.recommendation_service import (
    get_personal_recommendations as get_algo_recommendations,
    get_cart_recommendations as get_algo_cart_recommendations,
    get_similar_items as get_algo_similar_items
)
from collections import defaultdict

recommendation_router = APIRouter(tags=["Recommendations"])

@recommendation_router.post("/migrate")
async def migrate_to_ratings(session: Session = Depends(get_session)):
    #МИГРАЦИЯ
    """
    Миграция взаимодействий в таблицу рейтингов.
    Агрегирует все взаимодействия пользователя с весами.
    """
    session.exec(UserItemRating.__table__.delete())
    session.commit()

    weights = {
        'view': 1.0,
        'add_to_cart': 3.0,
        'purchase': 5.0
    }

    aggregated_ratings = defaultdict(float)
    interactions = session.exec(select(UserInteraction)).all()

    for inter in interactions:
        key = (inter.user_id, inter.item_type, inter.item_id)
        aggregated_ratings[key] += weights.get(inter.interaction_type, 0.0)

    for (user_id, item_type, item_id), rating in aggregated_ratings.items():
        new_rating = UserItemRating(
            user_id=user_id,
            item_type=item_type,
            item_id=item_id,
            rating=rating
        )
        session.add(new_rating)
    session.commit()

    return {"message": "Миграция завершена", "count": len(aggregated_ratings)}


@recommendation_router.post("/train")
async def train(background_tasks: BackgroundTasks, session: Session = Depends(get_session)):
    #ОБУЧЕНИЕ
    """
    Обучает ML-модель рекомендаций.
    Использует матричную факторизацию с учётом категорий товаров.
    
    Процесс обучения:
    1. Создаёт эмбеддинги пользователей
    2. Создаёт раздельные эмбеддинги для каждой категории товаров
    3. Обучает модель на основе рейтингов/взаимодействий
    
    Возвращает информацию об обучении.
    """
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


@recommendation_router.get("/personal/{user_id}")
async def get_personal(
    user_id: int, 
    top_k: int = 5, 
    use_ml: bool = True,
    session: Session = Depends(get_session)
):
    """
    Получить персональные рекомендации для пользователя.
    
    Args:
        user_id: ID пользователя
        top_k: Количество рекомендаций
        use_ml: Использовать ML-модель (True) или алгоритмический подход (False)
    
    ML-модель учитывает:
    - Предпочтения по категориям (на основе всех действий)
    - Скрытые паттерны в поведении пользователей
    - Характеристики товаров через эмбеддинги
    
    Алгоритмический подход:
    - Явное вычисление профиля предпочтений
    - Косинусная близость характеристик
    """
    try:
        if use_ml:
            recommendations = get_personal_recommendations_ml(user_id, session, top_k)
        else:
            recommendations = get_algo_recommendations(user_id, session, top_k)
        
        result = []
        for rec in recommendations:
            result.append({
                'type': rec['type'],
                'product': convert_product_for_display(rec['product'], rec['type']),
                'score': round(rec['score'], 4)
            })
        
        return {"recommendations": result, "method": "ml" if use_ml else "algorithmic"}
    
    except Exception as e:
        # Fallback на алгоритмический подход
        try:
            recommendations = get_algo_recommendations(user_id, session, top_k)
            result = [
                {
                    'type': rec['type'],
                    'product': convert_product_for_display(rec['product'], rec['type']),
                    'score': round(rec['score'], 4)
                }
                for rec in recommendations
            ]
            return {"recommendations": result, "method": "algorithmic_fallback"}
        except:
            return {"recommendations": [], "method": "none", "error": str(e)}


@recommendation_router.get("/cart/{user_id}")
async def get_cart_recs(
    user_id: int, 
    top_k: int = 5,
    use_ml: bool = True,
    session: Session = Depends(get_session)
):
    """
    Получить рекомендации для корзины.
    Подбираются только на основе действий add_to_cart и purchase.
    
    Args:
        user_id: ID пользователя
        top_k: Количество рекомендаций
        use_ml: Использовать ML-модель
    """
    try:
        if use_ml:
            recommendations = get_cart_recommendations_ml(user_id, session, top_k)
        else:
            recommendations = get_algo_cart_recommendations(user_id, session, top_k)
        
        result = []
        for rec in recommendations:
            result.append({
                'type': rec['type'],
                'product': convert_product_for_display(rec['product'], rec['type']),
                'score': round(rec['score'], 4)
            })
        
        return {"recommendations": result, "method": "ml" if use_ml else "algorithmic"}
    
    except Exception as e:
        try:
            recommendations = get_algo_cart_recommendations(user_id, session, top_k)
            result = [
                {
                    'type': rec['type'],
                    'product': convert_product_for_display(rec['product'], rec['type']),
                    'score': round(rec['score'], 4)
                }
                for rec in recommendations
            ]
            return {"recommendations": result, "method": "algorithmic_fallback"}
        except:
            return {"recommendations": [], "method": "none", "error": str(e)}


@recommendation_router.get("/similar/{item_type}/{item_id}")
async def get_similar(
    item_type: str, 
    item_id: int, 
    top_k: int = 5,
    use_ml: bool = True,
    session: Session = Depends(get_session)
):
    """
    Получить похожие товары для указанного товара.
    
    Подбираются товары той же категории с похожими характеристиками
    и совместимыми ключевыми атрибутами (сокет, бренд, тип памяти и т.д.).
    
    ML-модель комбинирует:
    - Косинусную близость эмбеддингов
    - Бонус за похожие характеристики (30% веса)
    - Фильтрацию по ключевым атрибутам совместимости
    """
    try:
        if use_ml:
            similar = get_similar_items_ml(item_type, item_id, session, top_k)
        else:
            similar = get_algo_similar_items(item_type, item_id, session, top_k)
        
        result = [convert_product_for_display(item, item_type) for item in similar]
        
        return {"similar_items": result, "method": "ml" if use_ml else "algorithmic"}
    
    except Exception as e:
        try:
            similar = get_algo_similar_items(item_type, item_id, session, top_k)
            result = [convert_product_for_display(item, item_type) for item in similar]
            return {"similar_items": result, "method": "algorithmic_fallback"}
        except:
            return {"similar_items": [], "method": "none", "error": str(e)}


@recommendation_router.get("/status")
async def get_status(session: Session = Depends(get_session)):
    """
    Проверить статус системы рекомендаций.
    """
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
    
    # Статистика данных
    interactions_count = len(session.exec(select(UserInteraction)).all())
    ratings_count = len(session.exec(select(UserItemRating)).all())
    user_count = len(session.exec(select(UserItemRating.user_id).distinct()).all())
    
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
            "unique_users": user_count
        }
    }
