# routes/search.py
"""
Поиск товаров по всему магазину.
"""
from fastapi import APIRouter, Depends, Query
from sqlmodel import Session, select
from database.connection import get_session
from models.processor import Processor
from models.motherboard import Motherboard
from models.graphics_card import GraphicsCard
from models.computer import Computer
from typing import List, Dict, Any, Optional

search_router = APIRouter(tags=["Search"])

MODEL_MAP = {
    'processor': Processor,
    'motherboard': Motherboard,
    'graphics_card': GraphicsCard,
    'computer': Computer
}

CATEGORY_NAMES = {
    'processor': 'Процессор',
    'motherboard': 'Материнская плата',
    'graphics_card': 'Видеокарта',
    'computer': 'Компьютер'
}


def search_in_model(session: Session, model: type, query: str, limit: int = 10) -> List[Dict[str, Any]]:
    """Поиск в конкретной модели товара."""
    items = session.exec(select(model).limit(100)).all()
    
    results = []
    query_lower = query.lower()
    
    for item in items:
        # Ищем по name
        name = getattr(item, 'name', '')
        if query_lower in name.lower():
            results.append({
                'id': item.id,
                'type': model.__tablename__,
                'name': name,
                'price': getattr(item, 'price', 0),
                'in_stock': getattr(item, 'in_stock', True),
                'image_url': getattr(item, 'image_url', None),
                'brand': getattr(item, 'brand', None)
            })
            continue
        
        # Ищем по brand
        brand = getattr(item, 'brand', None)
        if brand and query_lower in brand.lower():
            results.append({
                'id': item.id,
                'type': model.__tablename__,
                'name': name,
                'price': getattr(item, 'price', 0),
                'in_stock': getattr(item, 'in_stock', True),
                'image_url': getattr(item, 'image_url', None),
                'brand': brand
            })
    
    return results[:limit]


@search_router.get("/search")
async def search_products(
    q: str = Query(..., min_length=1, description="Поисковый запрос"),
    limit: int = Query(20, ge=1, le=100, description="Максимальное количество результатов"),
    category: Optional[str] = Query(None, description="Фильтр по категории"),
    session: Session = Depends(get_session)
):
    """
    Поиск товаров по названию и бренду.
    
    - **q**: Поисковый запрос
    - **limit**: Максимальное количество результатов (1-100)
    - **category**: Опциональный фильтр по категории (processor, motherboard, graphics_card, computer)
    """
    results = []
    
    if category and category in MODEL_MAP:
        # Поиск в конкретной категории
        results = search_in_model(session, MODEL_MAP[category], q, limit)
    else:
        # Поиск по всем категориям
        for item_type, model in MODEL_MAP.items():
            category_results = search_in_model(session, model, q, limit // len(MODEL_MAP) + 1)
            results.extend(category_results)
        
        # Сортируем по релевантности (сначала товары с полным совпадением)
        query_lower = q.lower()
        results.sort(key=lambda x: (
            0 if query_lower in x['name'].lower() else 1,
            0 if x.get('brand') and query_lower in x['brand'].lower() else 1
        ))
        results = results[:limit]
    
    return {
        "query": q,
        "total_results": len(results),
        "results": results,
        "categories": {
            name: CATEGORY_NAMES[name] 
            for name in MODEL_MAP.keys()
        }
    }


@search_router.get("/search/suggestions")
async def search_suggestions(
    q: str = Query(..., min_length=1, description="Поисковый запрос"),
    limit: int = Query(5, ge=1, le=20, description="Максимальное количество подсказок"),
    session: Session = Depends(get_session)
):
    """
    Получить подсказки для поиска (autocomplete).
    
    Возвращает список названий товаров, начинающихся с введённого текста.
    """
    suggestions = set()
    query_lower = q.lower()
    
    for model in MODEL_MAP.values():
        items = session.exec(select(model).limit(200)).all()
        for item in items:
            name = getattr(item, 'name', '')
            brand = getattr(item, 'brand', None)
            
            # Добавляем названия, начинающиеся с запроса
            if name.lower().startswith(query_lower):
                suggestions.add(name)
            
            # Добавляем бренды
            if brand and brand.lower().startswith(query_lower):
                suggestions.add(brand)
            
            if len(suggestions) >= limit * 2:
                break
    
    # Сортируем и возвращаем ограниченный набор
    sorted_suggestions = sorted(suggestions)[:limit]
    
    return {
        "query": q,
        "suggestions": sorted_suggestions
    }
