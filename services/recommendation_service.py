# services/recommendation_service.py
"""
Сервис рекомендаций товаров на основе:
1. Персональные рекомендации - по действиям пользователя с учётом категорий и характеристик
2. Похожие товары - по характеристикам в рамках одной категории
3. Рекомендации для корзины - только на основе add_to_cart и purchase
"""
from sqlmodel import Session, select
from models.interaction import UserInteraction
from models.rating import UserItemRating
from models.processor import Processor
from models.motherboard import Motherboard
from models.graphics_card import GraphicsCard
from models.computer import Computer
import numpy as np
from scipy.spatial.distance import cdist
import torch
import pickle
from collections import defaultdict
from typing import List, Dict, Any, Optional, Tuple

# Типы товаров
ITEM_TYPES = ['processor', 'motherboard', 'graphics_card', 'computer']

MODEL_MAP = {
    'processor': Processor,
    'motherboard': Motherboard,
    'graphics_card': GraphicsCard,
    'computer': Computer
}


def extract_item_features(item: Any, item_type: str) -> np.ndarray:
    """
    Извлекает признаки товара для вычисления похожести.
    Все признаки нормализуются относительно диапазона значений.
    """
    if item_type == 'processor':
        # Сокет, ядра, потоки, частоты, кэш, TDP
        return np.array([
            item.cores,
            item.threads,
            item.base_clock,
            item.boost_clock,
            item.cache,
            item.tdp,
            item.price
        ], dtype=float)
    
    elif item_type == 'motherboard':
        # Сокет (будет обрабатываться отдельно), чипсет, слоты, память, форм-фактор
        return np.array([
            item.memory_slots,
            item.max_memory,
            item.price
        ], dtype=float)
    
    elif item_type == 'graphics_card':
        # Память, тип памяти, частоты, потребление, длина
        return np.array([
            item.memory_size,
            item.core_clock,
            item.boost_clock,
            item.power_consumption,
            item.length,
            item.price
        ], dtype=float)
    
    elif item_type == 'computer':
        # RAM, хранилище, блок питания
        return np.array([
            item.ram_size,
            item.storage_size,
            item.power_supply,
            item.price
        ], dtype=float)
    
    return np.array([], dtype=float)


def get_key_attributes_for_similarity(item: Any, item_type: str) -> Dict[str, Any]:
    """
    Возвращает ключевые атрибуты для фильтрации похожих товаров.
    Например, для материнской платы это сокет и бренд.
    """
    if item_type == 'processor':
        return {
            'socket': getattr(item, 'socket', None),
            'brand': getattr(item, 'brand', None)
        }
    elif item_type == 'motherboard':
        return {
            'socket': getattr(item, 'socket', None),
            'brand': getattr(item, 'brand', None),
            'chipset': getattr(item, 'chipset', None)
        }
    elif item_type == 'graphics_card':
        return {
            'brand': getattr(item, 'brand', None),
            'memory_type': getattr(item, 'memory_type', None)
        }
    elif item_type == 'computer':
        # Для компьютеров смотрим на компоненты
        return {}
    
    return {}


def normalize_features(features: np.ndarray) -> np.ndarray:
    """
    Нормализует признаки для корректного вычисления расстояний.
    Использует min-max нормализацию по каждому признаку.
    """
    if len(features) == 0:
        return features
    
    normalized = np.zeros_like(features)
    for i in range(features.shape[1]):
        col = features[:, i]
        min_val = np.min(col)
        max_val = np.max(col)
        if max_val - min_val > 0:
            normalized[:, i] = (col - min_val) / (max_val - min_val)
        else:
            normalized[:, i] = 0.5
    
    return normalized


def get_similar_items(item_type: str, item_id: int, session: Session, top_k: int = 5) -> List[Any]:
    """
    Возвращает список похожих товаров в рамках одной категории.
    Подбирает товары с похожими характеристиками и совместимыми ключевыми атрибутами.
    """
    model = MODEL_MAP.get(item_type)
    if not model:
        return []
    
    # Получаем все товары этой категории
    all_items = session.exec(select(model)).all()
    if not all_items:
        return []
    
    # Находим целевой товар
    target_item = None
    target_idx = None
    for i, item in enumerate(all_items):
        if item.id == item_id:
            target_item = item
            target_idx = i
            break
    
    if target_item is None:
        return []
    
    # Получаем ключевые атрибуты для фильтрации
    key_attrs = get_key_attributes_for_similarity(target_item, item_type)
    
    # Фильтруем товары по ключевым атрибутам (для совместимости)
    filtered_items = []
    filtered_indices = []
    for i, item in enumerate(all_items):
        if item.id == item_id:
            continue  # Пропускаем сам товар
        
        match = True
        for attr, value in key_attrs.items():
            if value is not None:
                item_value = getattr(item, attr, None)
                # Для сокета - точное совпадение
                if attr == 'socket':
                    if item_value != value:
                        match = False
                        break
                # Для бренда - точное совпадение
                elif attr == 'brand':
                    if item_value != value:
                        match = False
                        break
                # Для чипсета - точное совпадение
                elif attr == 'chipset':
                    if item_value != value:
                        match = False
                        break
                # Для типа памяти - точное совпадение
                elif attr == 'memory_type':
                    if item_value != value:
                        match = False
                        break
        
        if match:
            filtered_items.append(item)
            filtered_indices.append(i)
    
    # Если после фильтрации ничего не осталось, берём все товары
    if not filtered_items:
        filtered_items = all_items
        filtered_indices = list(range(len(all_items)))
    
    # Извлекаем признаки для всех товаров
    features = np.array([extract_item_features(item, item_type) for item in all_items], dtype=float)
    
    if len(features) == 0 or features.shape[1] == 0:
        return []
    
    # Нормализуем признаки
    features_norm = normalize_features(features)
    
    # Вычисляем расстояния до целевого товара
    target_features = features_norm[[target_idx]]
    filtered_features = features_norm[filtered_indices]
    
    if len(filtered_features) == 0:
        return []
    
    dists = cdist(target_features, filtered_features, metric='cosine')[0]
    
    # Сортируем по расстоянию
    sorted_indices = np.argsort(dists)[:top_k]
    
    similar_items = [filtered_items[i] for i in sorted_indices]
    
    return similar_items


def get_user_category_preferences(user_id: int, session: Session) -> Dict[str, float]:
    """
    Вычисляет предпочтения пользователя по категориям на основе всех взаимодействий.
    Возвращает словарь {category: weight}.
    """
    interactions = session.exec(
        select(UserInteraction).where(UserInteraction.user_id == user_id)
    ).all()
    
    if not interactions:
        return {}
    
    # Веса для типов взаимодействий
    weights = {
        'view': 1.0,
        'add_to_cart': 3.0,
        'purchase': 5.0
    }
    
    category_scores = defaultdict(float)
    
    for inter in interactions:
        weight = weights.get(inter.interaction_type, 1.0)
        category_scores[inter.item_type] += weight
    
    # Нормализуем веса
    total = sum(category_scores.values())
    if total > 0:
        category_scores = {k: v / total for k, v in category_scores.items()}
    
    return dict(category_scores)


def get_personal_recommendations(user_id: int, session: Session, top_k: int = 5) -> List[Dict[str, Any]]:
    """
    Возвращает персональные рекомендации для пользователя.
    Учитывает:
    1. Предпочтения по категориям (на основе всех действий)
    2. Характеристики просмотренных/купленных товаров
    3. Исключает уже оценённые товары
    """
    # Получаем предпочтения по категориям
    category_prefs = get_user_category_preferences(user_id, session)
    
    if not category_prefs:
        return []
    
    # Получаем все взаимодействия пользователя
    interactions = session.exec(
        select(UserInteraction).where(UserInteraction.user_id == user_id)
    ).all()
    
    # Группируем взаимодействия по типам товаров
    user_items_by_category = defaultdict(list)
    for inter in interactions:
        user_items_by_category[inter.item_type].append({
            'item_id': inter.item_id,
            'item_type': inter.item_type,
            'interaction_type': inter.interaction_type,
            'weight': {'view': 1.0, 'add_to_cart': 3.0, 'purchase': 5.0}.get(inter.interaction_type, 1.0)
        })
    
    # Получаем уже оценённые товары (исключаем из рекомендаций)
    user_ratings = session.exec(
        select(UserItemRating).where(UserItemRating.user_id == user_id)
    ).all()
    rated_items = {(r.item_type, r.item_id) for r in user_ratings}
    
    recommendations = []
    
    # Для каждой категории, которую предпочитает пользователь
    for category, category_weight in sorted(category_prefs.items(), key=lambda x: -x[1]):
        if category not in MODEL_MAP:
            continue
        
        model = MODEL_MAP[category]
        
        # Получаем товары этой категории
        all_items = session.exec(select(model)).all()
        if not all_items:
            continue
        
        # Извлекаем признаки товаров пользователя в этой категории
        user_item_ids = [item['item_id'] for item in user_items_by_category.get(category, [])]
        user_items = [item for item in all_items if item.id in user_item_ids]
        
        if not user_items:
            continue
        
        # Вычисляем "профиль предпочтений" пользователя в этой категории
        # как взвешенную среднюю характеристику просмотренных товаров
        user_features = []
        user_weights = []
        
        for ui in user_items:
            features = extract_item_features(ui, category)
            if len(features) > 0:
                user_features.append(features)
                # Находим вес для этого товара
                item_data = next((item for item in user_items_by_category[category] if item['item_id'] == ui.id), None)
                user_weights.append(item_data['weight'] if item_data else 1.0)
        
        if not user_features:
            continue
        
        user_features = np.array(user_features, dtype=float)
        user_weights = np.array(user_weights, dtype=float)
        
        # Взвешенное среднее
        weighted_avg = np.average(user_features, axis=0, weights=user_weights)
        
        # Нормализуем признаки всех товаров категории
        all_features = np.array([extract_item_features(item, category) for item in all_items], dtype=float)
        if len(all_features) == 0 or all_features.shape[1] == 0:
            continue
        
        all_features_norm = normalize_features(all_features)
        weighted_avg_norm = normalize_features(weighted_avg.reshape(1, -1))[0]
        
        # Вычисляем расстояния до профиля пользователя
        dists = cdist([weighted_avg_norm], all_features_norm, metric='cosine')[0]
        
        # Исключаем уже просмотренные товары
        for i, item in enumerate(all_items):
            if (category, item.id) in rated_items or item.id in user_item_ids:
                dists[i] = np.inf
        
        # Берём топ товаров для этой категории
        n_rec = max(1, int(top_k * category_weight))
        sorted_indices = np.argsort(dists)[:n_rec]
        
        for idx in sorted_indices:
            if dists[idx] == np.inf:
                continue
            item = all_items[idx]
            recommendations.append({
                'type': category,
                'product': item,
                'score': 1.0 - dists[idx]  # Конвертируем расстояние в схожесть
            })
    
    # Сортируем по скорингу и возвращаем топ-K
    recommendations.sort(key=lambda x: -x['score'])
    
    return recommendations[:top_k]


def get_cart_recommendations(user_id: int, session: Session, top_k: int = 5) -> List[Dict[str, Any]]:
    """
    Возвращает рекомендации для корзины.
    Подбираются только на основе действий add_to_cart и purchase.
    Учитываются категории товаров в корзине и их характеристики.
    """
    # Получаем только add_to_cart и purchase взаимодействия
    interactions = session.exec(
        select(UserInteraction).where(
            (UserInteraction.user_id == user_id) &
            (UserInteraction.interaction_type.in_(['add_to_cart', 'purchase']))
        )
    ).all()
    
    if not interactions:
        return []
    
    # Веса для типов взаимодействий
    weights = {
        'add_to_cart': 3.0,
        'purchase': 5.0
    }
    
    # Группируем по категориям
    cart_items_by_category = defaultdict(list)
    for inter in interactions:
        cart_items_by_category[inter.item_type].append({
            'item_id': inter.item_id,
            'weight': weights.get(inter.interaction_type, 3.0)
        })
    
    # Получаем уже оценённые товары
    user_ratings = session.exec(
        select(UserItemRating).where(UserItemRating.user_id == user_id)
    ).all()
    rated_items = {(r.item_type, r.item_id) for r in user_ratings}
    
    recommendations = []
    
    # Для каждой категории в корзине
    for category, items in cart_items_by_category.items():
        if category not in MODEL_MAP:
            continue
        
        model = MODEL_MAP[category]
        all_items = session.exec(select(model)).all()
        if not all_items:
            continue
        
        # Получаем товары пользователя в этой категории
        user_item_ids = [item['item_id'] for item in items]
        user_weights = [item['weight'] for item in items]
        
        user_items = [item for item in all_items if item.id in user_item_ids]
        if not user_items:
            continue
        
        # Вычисляем профиль предпочтений
        user_features = []
        actual_weights = []
        
        for ui in user_items:
            features = extract_item_features(ui, category)
            if len(features) > 0:
                user_features.append(features)
                idx = user_item_ids.index(ui.id)
                actual_weights.append(user_weights[idx])
        
        if not user_features:
            continue
        
        user_features = np.array(user_features, dtype=float)
        actual_weights = np.array(actual_weights, dtype=float)
        
        weighted_avg = np.average(user_features, axis=0, weights=actual_weights)
        
        # Нормализуем
        all_features = np.array([extract_item_features(item, category) for item in all_items], dtype=float)
        if len(all_features) == 0 or all_features.shape[1] == 0:
            continue
        
        all_features_norm = normalize_features(all_features)
        weighted_avg_norm = normalize_features(weighted_avg.reshape(1, -1))[0]
        
        # Вычисляем расстояния
        dists = cdist([weighted_avg_norm], all_features_norm, metric='cosine')[0]
        
        # Исключаем уже добавленные в корзину и оценённые
        for i, item in enumerate(all_items):
            if (category, item.id) in rated_items or item.id in user_item_ids:
                dists[i] = np.inf
        
        # Берём топ для этой категории
        n_rec = max(1, top_k // len(cart_items_by_category))
        sorted_indices = np.argsort(dists)[:n_rec]
        
        for idx in sorted_indices:
            if dists[idx] == np.inf:
                continue
            item = all_items[idx]
            recommendations.append({
                'type': category,
                'product': item,
                'score': 1.0 - dists[idx]
            })
    
    # Сортируем и возвращаем топ
    recommendations.sort(key=lambda x: -x['score'])
    
    return recommendations[:top_k]


def convert_product_for_display(product: Any, product_type: str) -> Dict[str, Any]:
    """
    Конвертирует продукт из БД в формат для отображения.
    """
    import json
    
    result = {
        "id": product.id,
        "name": product.name,
        "price": getattr(product, 'price', 0.0),
        "in_stock": getattr(product, 'in_stock', True),
        "stock_quantity": getattr(product, 'stock_quantity', 0),
        "image_url": getattr(product, 'image_url', ''),
        "description": getattr(product, 'description', '')
    }
    
    if hasattr(product, 'brand'):
        result["brand"] = product.brand
    
    # Специфичные атрибуты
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
    
    # Specifications
    if hasattr(product, 'specifications') and product.specifications:
        try:
            result["specifications"] = json.loads(product.specifications)
        except:
            result["specifications"] = {}
    else:
        result["specifications"] = {}
    
    return result
