# services/ml_recommendation_service.py
"""
ML-сервис рекомендаций с обучением эмбеддингов.
Использует матричную факторизацию с учётом категорий товаров.

Особенности:
1. Раздельные эмбеддинги для каждой категории товаров
2. Учёт характеристик товаров при вычислении похожести
3. Персональные рекомендации на основе всех взаимодействий
4. Рекомендации для корзины только на основе add_to_cart и purchase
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
import torch.nn as nn
import torch.optim as optim
import pickle
from collections import defaultdict
from typing import List, Dict, Any, Optional, Tuple
import os

# Типы товаров
ITEM_TYPES = ['processor', 'motherboard', 'graphics_card', 'computer']

MODEL_MAP = {
    'processor': Processor,
    'motherboard': Motherboard,
    'graphics_card': GraphicsCard,
    'computer': Computer
}

# Пути для сохранения моделей
USER_EMB_PATH = 'user_emb.pt'
ITEM_EMB_PATH = 'item_emb.pt'
CATEGORY_EMB_PATH = 'category_emb.pt'
MAPS_PATH = 'maps.pkl'


class CategoryAwareMatrixFactorization(nn.Module):
    """
    Модель матричной факторизации с учётом категорий.
    Каждая категория товаров имеет свой собственный эмбеддинг-слой.
    """
    def __init__(self, n_users: int, n_items_per_category: Dict[str, int], 
                 emb_dim: int = 32, n_categories: int = 4):
        super().__init__()
        self.emb_dim = emb_dim
        self.n_users = n_users
        self.n_items_per_category = n_items_per_category
        
        # Эмбеддинг пользователей
        self.user_emb = nn.Embedding(n_users, emb_dim)
        
        # Эмбеддинги товаров для каждой категории
        self.category_item_embs = nn.ModuleDict({
            cat: nn.Embedding(n_items, emb_dim) 
            for cat, n_items in n_items_per_category.items()
        })
        
        # Эмбеддинг категорий для учёта предпочтений пользователя по категориям
        self.category_emb = nn.Embedding(n_categories, emb_dim)
        
        # Инициализация весов
        nn.init.normal_(self.user_emb.weight, mean=0.0, std=0.1)
        for emb in self.category_item_embs.values():
            nn.init.normal_(emb.weight, mean=0.0, std=0.1)
        nn.init.normal_(self.category_emb.weight, mean=0.0, std=0.1)
    
    def forward(self, user_ids: torch.Tensor, item_category_ids: torch.Tensor, 
                item_ids: torch.Tensor, category_indices: torch.Tensor):
        """
        user_ids: индексы пользователей
        item_category_ids: индексы категорий товаров (0-3)
        item_ids: индексы товаров внутри их категории
        category_indices: позиция категории в общем списке товаров
        """
        user_vecs = self.user_emb(user_ids)
        
        # Выбираем эмбеддинг товара из соответствующей категории
        item_vecs = torch.zeros_like(user_vecs)
        for cat_idx, cat_name in enumerate(ITEM_TYPES):
            mask = (item_category_ids == cat_idx)
            if mask.any():
                cat_item_ids = item_ids[mask]
                item_vecs[mask] = self.category_item_embs[cat_name](cat_item_ids)
        
        # Скалярное произведение
        return (user_vecs * item_vecs).sum(dim=1)
    
    def get_user_embedding(self, user_idx: int) -> torch.Tensor:
        return self.user_emb.weight[user_idx]
    
    def get_item_embedding(self, category: str, item_idx: int) -> torch.Tensor:
        return self.category_item_embs[category].weight[item_idx]
    
    def get_all_item_embeddings(self, category: str) -> torch.Tensor:
        return self.category_item_embs[category].weight


def extract_item_features(item: Any, item_type: str) -> np.ndarray:
    """Извлекает признаки товара для вычисления похожести."""
    if item_type == 'processor':
        return np.array([
            item.cores, item.threads, item.base_clock, item.boost_clock,
            item.cache, item.tdp, item.price
        ], dtype=float)
    elif item_type == 'motherboard':
        return np.array([
            item.memory_slots, item.max_memory, item.price
        ], dtype=float)
    elif item_type == 'graphics_card':
        return np.array([
            item.memory_size, item.core_clock, item.boost_clock,
            item.power_consumption, item.length, item.price
        ], dtype=float)
    elif item_type == 'computer':
        return np.array([
            item.ram_size, item.storage_size, item.power_supply, item.price
        ], dtype=float)
    return np.array([], dtype=float)


def normalize_features(features: np.ndarray) -> np.ndarray:
    """Нормализует признаки для корректного вычисления расстояний."""
    if len(features) == 0:
        return features
    normalized = np.zeros_like(features)
    for i in range(features.shape[1]):
        col = features[:, i]
        min_val, max_val = np.min(col), np.max(col)
        if max_val - min_val > 0:
            normalized[:, i] = (col - min_val) / (max_val - min_val)
        else:
            normalized[:, i] = 0.5
    return normalized


def train_model(session: Session, emb_dim: int = 32, epochs: int = 100, 
                lr: float = 0.01) -> Dict[str, Any]:
    """
    Обучает модель матричной факторизации с учётом категорий.
    
    Args:
        session: Сессия базы данных
        emb_dim: Размерность эмбеддингов
        epochs: Количество эпох обучения
        lr: Скорость обучения
    
    Returns:
        Словарь с информацией об обучении
    """
    # Получаем уникальных пользователей
    user_ids = list(session.exec(
        select(UserItemRating.user_id).distinct()
    ).all())
    
    if not user_ids:
        # Пробуем получить из взаимодействий
        interactions = session.exec(select(UserInteraction.user_id).distinct()).all()
        user_ids = list(interactions)
    
    if not user_ids:
        raise ValueError("Нет данных пользователей для обучения")
    
    u2i = {uid: idx for idx, uid in enumerate(user_ids)}
    n_users = len(u2i)
    
    # Получаем товары по категориям
    n_items_per_category = {}
    category_item_ids = {}  # category -> [item_ids]
    category_i2i = {}  # category -> {item_id: idx}
    
    for cat in ITEM_TYPES:
        model = MODEL_MAP[cat]
        items = session.exec(select(model.id)).all()
        category_item_ids[cat] = list(items)
        category_i2i[cat] = {iid: idx for idx, iid in enumerate(items)}
        n_items_per_category[cat] = len(items)
    
    total_items = sum(n_items_per_category.values())
    
    if total_items == 0:
        raise ValueError("Нет товаров для обучения")
    
    # Создаём отображения
    i2i_global = {}  # (category, item_id) -> global_idx
    global_to_category = {}  # global_idx -> (category, item_id)
    global_idx = 0
    
    for cat in ITEM_TYPES:
        for iid in category_item_ids[cat]:
            i2i_global[(cat, iid)] = global_idx
            global_to_category[global_idx] = (cat, iid)
            global_idx += 1
    
    # Получаем данные для обучения
    ratings = session.exec(select(UserItemRating)).all()
    train_data = []
    
    weights = {'view': 1.0, 'add_to_cart': 3.0, 'purchase': 5.0}
    
    for r in ratings:
        if r.user_id not in u2i:
            continue
        if r.item_type not in category_i2i:
            continue
        if r.item_id not in category_i2i[r.item_type]:
            continue
        
        user_idx = u2i[r.user_id]
        item_idx = category_i2i[r.item_type][r.item_id]
        cat_idx = ITEM_TYPES.index(r.item_type)
        
        train_data.append({
            'user_idx': user_idx,
            'item_idx': item_idx,
            'cat_idx': cat_idx,
            'rating': min(r.rating, 10.0)  # Ограничиваем рейтинг
        })
    
    # Если нет рейтингов, используем взаимодействия
    if not train_data:
        interactions = session.exec(select(UserInteraction)).all()
        aggregated = defaultdict(float)
        
        for inter in interactions:
            key = (inter.user_id, inter.item_type, inter.item_id)
            aggregated[key] += weights.get(inter.interaction_type, 1.0)
        
        for (user_id, item_type, item_id), rating in aggregated.items():
            if user_id not in u2i:
                continue
            if item_type not in category_i2i:
                continue
            if item_id not in category_i2i[item_type]:
                continue
            
            user_idx = u2i[user_id]
            item_idx = category_i2i[item_type][item_id]
            cat_idx = ITEM_TYPES.index(item_type)
            
            train_data.append({
                'user_idx': user_idx,
                'item_idx': item_idx,
                'cat_idx': cat_idx,
                'rating': min(rating, 10.0)
            })
    
    if not train_data:
        raise ValueError("Нет данных для обучения")
    
    # Создаём модель
    model = CategoryAwareMatrixFactorization(
        n_users=n_users,
        n_items_per_category=n_items_per_category,
        emb_dim=emb_dim,
        n_categories=len(ITEM_TYPES)
    )
    
    optimizer = optim.Adam(model.parameters(), lr=lr)
    loss_fn = nn.MSELoss()
    
    # Обучение
    print(f"Начало обучения: {n_users} пользователей, {total_items} товаров, {len(train_data)} оценок")
    
    for epoch in range(epochs):
        total_loss = 0.0
        np.random.shuffle(train_data)
        
        for sample in train_data:
            user_tensor = torch.tensor([sample['user_idx']], dtype=torch.long)
            cat_tensor = torch.tensor([sample['cat_idx']], dtype=torch.long)
            item_tensor = torch.tensor([sample['item_idx']], dtype=torch.long)
            cat_idx_tensor = torch.tensor([ITEM_TYPES.index(ITEM_TYPES[sample['cat_idx']])], dtype=torch.long)
            
            pred = model(user_tensor, cat_tensor, item_tensor, cat_idx_tensor)
            target = torch.tensor([sample['rating']], dtype=torch.float32)
            
            loss = loss_fn(pred, target)
            total_loss += loss.item()
            
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
        
        avg_loss = total_loss / len(train_data)
        if (epoch + 1) % 10 == 0:
            print(f"Epoch {epoch+1}/{epochs}, Loss: {avg_loss:.4f}")
    
    # Сохраняем эмбеддинги
    torch.save(model.user_emb.state_dict(), USER_EMB_PATH)
    
    # Сохраняем эмбеддинги товаров по категориям
    category_embs = {
        cat: model.category_item_embs[cat].state_dict() 
        for cat in ITEM_TYPES
    }
    torch.save(category_embs, ITEM_EMB_PATH)
    
    # Сохраняем эмбеддинг категорий
    torch.save(model.category_emb.state_dict(), CATEGORY_EMB_PATH)
    
    # Сохраняем отображения
    maps = {
        'u2i': u2i,
        'i2u': {v: k for k, v in u2i.items()},
        'category_i2i': category_i2i,
        'category_item_ids': category_item_ids,
        'i2i_global': i2i_global,
        'global_to_category': global_to_category,
        'item_types': ITEM_TYPES,
        'emb_dim': emb_dim,
        'n_users': n_users,
        'n_items_per_category': n_items_per_category
    }
    
    with open(MAPS_PATH, 'wb') as f:
        pickle.dump(maps, f)
    
    return {
        'message': 'Обучение завершено',
        'users': n_users,
        'items_per_category': n_items_per_category,
        'total_items': total_items,
        'train_samples': len(train_data),
        'final_loss': avg_loss,
        'emb_dim': emb_dim
    }


def load_model() -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Загружает обученную модель и отображения."""
    if not os.path.exists(MAPS_PATH):
        raise FileNotFoundError(f"Файл {MAPS_PATH} не найден. Сначала обучите модель.")
    
    with open(MAPS_PATH, 'rb') as f:
        maps = pickle.load(f)
    
    emb_dim = maps.get('emb_dim', 32)
    n_users = maps.get('n_users', 0)
    n_items_per_category = maps.get('n_items_per_category', {})
    
    # Загружаем эмбеддинги
    user_emb = nn.Embedding(n_users, emb_dim)
    user_emb.load_state_dict(torch.load(USER_EMB_PATH, weights_only=True))
    
    category_embs = {}
    loaded_embs = torch.load(ITEM_EMB_PATH, weights_only=True)
    
    for cat in ITEM_TYPES:
        if cat in loaded_embs:
            n_items = n_items_per_category.get(cat, 0)
            emb = nn.Embedding(n_items, emb_dim)
            emb.load_state_dict(loaded_embs[cat])
            category_embs[cat] = emb
    
    category_emb = nn.Embedding(len(ITEM_TYPES), emb_dim)
    if os.path.exists(CATEGORY_EMB_PATH):
        category_emb.load_state_dict(torch.load(CATEGORY_EMB_PATH, weights_only=True))
    
    model_data = {
        'user_emb': user_emb,
        'category_embs': category_embs,
        'category_emb': category_emb,
        'emb_dim': emb_dim
    }
    
    return model_data, maps


def get_personal_recommendations_ml(user_id: int, session: Session, 
                                    top_k: int = 5) -> List[Dict[str, Any]]:
    """
    Персональные рекомендации на основе ML-модели.
    Учитывает предпочтения по категориям и похожие характеристики.
    """
    try:
        model_data, maps = load_model()
    except FileNotFoundError:
        return []
    
    u2i = maps['u2i']
    category_i2i = maps['category_i2i']
    category_item_ids = maps['category_item_ids']
    emb_dim = maps['emb_dim']
    
    if user_id not in u2i:
        return []
    
    user_idx = u2i[user_id]
    user_emb = model_data['user_emb']
    category_embs = model_data['category_embs']
    
    # Получаем вектор пользователя
    user_vec = user_emb.weight[user_idx].unsqueeze(0)  # (1, emb_dim)
    
    # Получаем предпочтения пользователя по категориям
    category_prefs = get_user_category_preferences(user_id, session)
    
    # Исключаем уже оценённые товары
    user_ratings = session.exec(
        select(UserItemRating).where(UserItemRating.user_id == user_id)
    ).all()
    rated_items = {(r.item_type, r.item_id) for r in user_ratings}
    
    recommendations = []
    
    # Для каждой категории
    for cat_idx, cat in enumerate(ITEM_TYPES):
        if cat not in category_embs:
            continue
        
        cat_weight = category_prefs.get(cat, 0.1)  # Вес категории
        item_emb_layer = category_embs[cat]
        item_embeddings = item_emb_layer.weight  # (n_items, emb_dim)
        
        # Вычисляем скоринг для всех товаров категории
        scores = torch.matmul(user_vec, item_embeddings.t()).squeeze()  # (n_items,)
        
        # Применяем вес категории
        scores = scores * (1.0 + cat_weight)
        
        # Исключаем оценённые товары
        cat_items = category_item_ids[cat]
        for i, item_id in enumerate(cat_items):
            if (cat, item_id) in rated_items:
                scores[i] = -1e9
        
        # Берём топ для этой категории
        n_rec = max(1, int(top_k * cat_weight)) if cat_weight > 0 else 1
        top_scores, top_indices = torch.topk(scores, min(n_rec, len(scores)))
        
        model = MODEL_MAP[cat]
        for score, idx in zip(top_scores.tolist(), top_indices.tolist()):
            if score == -1e9:
                continue
            item_id = cat_items[idx]
            item = session.get(model, item_id)
            if item:
                recommendations.append({
                    'type': cat,
                    'product': item,
                    'score': score
                })
    
    # Сортируем по скорингу
    recommendations.sort(key=lambda x: -x['score'])
    
    return recommendations[:top_k]


def get_cart_recommendations_ml(user_id: int, session: Session, 
                                top_k: int = 5) -> List[Dict[str, Any]]:
    """
    Рекомендации для корзины на основе ML-модели.
    Только add_to_cart и purchase взаимодействия.
    """
    try:
        model_data, maps = load_model()
    except FileNotFoundError:
        return []
    
    u2i = maps['u2i']
    category_i2i = maps['category_i2i']
    category_item_ids = maps['category_item_ids']
    
    if user_id not in u2i:
        return []
    
    user_idx = u2i[user_id]
    user_emb = model_data['user_emb']
    category_embs = model_data['category_embs']
    
    # Получаем только add_to_cart и purchase
    interactions = session.exec(
        select(UserInteraction).where(
            (UserInteraction.user_id == user_id) &
            (UserInteraction.interaction_type.in_(['add_to_cart', 'purchase']))
        )
    ).all()
    
    if not interactions:
        return []
    
    # Веса
    weights = {'add_to_cart': 3.0, 'purchase': 5.0}
    
    # Предпочтения по категориям только для корзины
    category_scores = defaultdict(float)
    for inter in interactions:
        category_scores[inter.item_type] += weights.get(inter.interaction_type, 3.0)
    
    total = sum(category_scores.values())
    if total > 0:
        category_prefs = {k: v / total for k, v in category_scores.items()}
    else:
        return []
    
    # Исключаем уже добавленные в корзину
    user_ratings = session.exec(
        select(UserItemRating).where(UserItemRating.user_id == user_id)
    ).all()
    rated_items = {(r.item_type, r.item_id) for r in user_ratings}
    
    # Также исключаем товары из interactions
    interacted_items = {(inter.item_type, inter.item_id) for inter in interactions}
    
    recommendations = []
    user_vec = user_emb.weight[user_idx].unsqueeze(0)
    
    for cat_idx, cat in enumerate(ITEM_TYPES):
        if cat not in category_embs or cat not in category_prefs:
            continue
        
        cat_weight = category_prefs[cat]
        item_emb_layer = category_embs[cat]
        item_embeddings = item_emb_layer.weight
        
        scores = torch.matmul(user_vec, item_embeddings.t()).squeeze()
        scores = scores * (1.0 + cat_weight)
        
        cat_items = category_item_ids[cat]
        for i, item_id in enumerate(cat_items):
            if (cat, item_id) in rated_items or (cat, item_id) in interacted_items:
                scores[i] = -1e9
        
        n_rec = max(1, int(top_k * cat_weight))
        top_scores, top_indices = torch.topk(scores, min(n_rec, len(scores)))
        
        model = MODEL_MAP[cat]
        for score, idx in zip(top_scores.tolist(), top_indices.tolist()):
            if score == -1e9:
                continue
            item_id = cat_items[idx]
            item = session.get(model, item_id)
            if item:
                recommendations.append({
                    'type': cat,
                    'product': item,
                    'score': score
                })
    
    recommendations.sort(key=lambda x: -x['score'])
    
    return recommendations[:top_k]


def get_similar_items_ml(item_type: str, item_id: int, session: Session,
                         top_k: int = 5) -> List[Any]:
    """
    Похожие товары на основе ML-эмбеддингов и характеристик.
    Комбинирует косинусную близость эмбеддингов с фильтрацией по ключевым атрибутам.
    """
    try:
        model_data, maps = load_model()
    except FileNotFoundError:
        # Fallback на алгоритмический подход
        from services.recommendation_service import get_similar_items
        return get_similar_items(item_type, item_id, session, top_k)
    
    category_embs = model_data['category_embs']
    category_i2i = maps['category_i2i']
    category_item_ids = maps['category_item_ids']
    
    if item_type not in category_embs:
        from services.recommendation_service import get_similar_items
        return get_similar_items(item_type, item_id, session, top_k)
    
    model = MODEL_MAP[item_type]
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
    
    # Получаем эмбеддинги товаров
    item_emb_layer = category_embs[item_type]
    cat_i2i = category_i2i[item_type]
    cat_items = category_item_ids[item_type]
    
    # Вычисляем эмбеддинг целевого товара
    if item_id not in cat_i2i:
        from services.recommendation_service import get_similar_items
        return get_similar_items(item_type, item_id, session, top_k)

    target_emb_idx = cat_i2i[item_id]
    target_emb = item_emb_layer.weight[target_emb_idx].unsqueeze(0)

    # Вычисляем похожие товары по эмбеддингам
    all_embs = item_emb_layer.weight
    scores = torch.matmul(target_emb, all_embs.t()).squeeze()

    # Фильтруем по ключевым атрибутам и характеристикам
    filtered_scores = []

    for i, item in enumerate(all_items):
        if item.id == item_id:
            continue

        # Проверка ключевых атрибутов
        match = True
        for attr, value in key_attrs.items():
            if value is not None:
                item_value = getattr(item, attr, None)
                if attr == 'socket' and item_value != value:
                    match = False
                    break
                elif attr == 'brand' and item_value != value:
                    match = False
                    break
                elif attr == 'chipset' and item_value != value:
                    match = False
                    break
                elif attr == 'memory_type' and item_value != value:
                    match = False
                    break

        if match:
            # Добавляем бонус за похожие характеристики
            target_features = extract_item_features(target_item, item_type)
            item_features = extract_item_features(item, item_type)

            if len(target_features) > 0 and len(item_features) > 0:
                features_matrix = np.vstack([target_features, item_features])
                features_norm = normalize_features(features_matrix)

                # Косинусная близость характеристик
                feat_dist = cdist([features_norm[0]], [features_norm[1]], metric='cosine')[0][0]
                feature_bonus = (1.0 - feat_dist) * 0.3  # 30% бонуса от характеристик

                if item.id in cat_i2i:
                    emb_idx = cat_i2i[item.id]
                    emb_score = scores[emb_idx].item()
                    filtered_scores.append((item, emb_score + feature_bonus))

    # Если не нашли товаров с совпадающими атрибутами, используем только эмбеддинги
    if not filtered_scores:
        cat_items = category_item_ids[item_type]
        for i, item in enumerate(all_items):
            if item.id == item_id:
                continue
            if item.id in cat_i2i:
                emb_idx = cat_i2i[item.id]
                emb_score = scores[emb_idx].item()
                # Добавляем небольшой бонус за характеристики
                target_features = extract_item_features(target_item, item_type)
                item_features = extract_item_features(item, item_type)
                if len(target_features) > 0 and len(item_features) > 0:
                    features_matrix = np.vstack([target_features, item_features])
                    features_norm = normalize_features(features_matrix)
                    feat_dist = cdist([features_norm[0]], [features_norm[1]], metric='cosine')[0][0]
                    feature_bonus = (1.0 - feat_dist) * 0.2
                    filtered_scores.append((item, emb_score + feature_bonus))
                else:
                    filtered_scores.append((item, emb_score))

    # Сортируем по комбинированному скорингу
    filtered_scores.sort(key=lambda x: -x[1])

    return [item for item, score in filtered_scores[:top_k]]


def get_key_attributes_for_similarity(item: Any, item_type: str) -> Dict[str, Any]:
    """Возвращает ключевые атрибуты для фильтрации похожих товаров."""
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
        return {}
    return {}


def get_user_category_preferences(user_id: int, session: Session) -> Dict[str, float]:
    """Вычисляет предпочтения пользователя по категориям."""
    interactions = session.exec(
        select(UserInteraction).where(UserInteraction.user_id == user_id)
    ).all()
    
    if not interactions:
        return {}
    
    weights = {'view': 1.0, 'add_to_cart': 3.0, 'purchase': 5.0}
    category_scores = defaultdict(float)
    
    for inter in interactions:
        category_scores[inter.item_type] += weights.get(inter.interaction_type, 1.0)
    
    total = sum(category_scores.values())
    if total > 0:
        return {k: v / total for k, v in category_scores.items()}
    
    return {}


def convert_product_for_display(product: Any, product_type: str, session: Session = None) -> Dict[str, Any]:
    """Конвертирует продукт из БД в формат для отображения."""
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
        for attr in ['description', 'ram_size', 'storage_size', 'power_supply', 'case']:
            if hasattr(product, attr):
                result[attr] = getattr(product, attr)
        
        # Получаем названия комплектующих вместо ID
        # Сначала пробуем через связи (Relationship), затем через отдельные запросы
        motherboard = getattr(product, 'motherboard', None)
        if motherboard:
            result["motherboard_name"] = motherboard.name
        elif session and hasattr(product, 'motherboard_id') and product.motherboard_id:
            motherboard = session.get(Motherboard, product.motherboard_id)
            if motherboard:
                result["motherboard_name"] = motherboard.name
        
        processor = getattr(product, 'processor', None)
        if processor:
            result["processor_name"] = processor.name
        elif session and hasattr(product, 'processor_id') and product.processor_id:
            processor = session.get(Processor, product.processor_id)
            if processor:
                result["processor_name"] = processor.name
        
        graphics_card = getattr(product, 'graphics_card', None)
        if graphics_card:
            result["graphics_card_name"] = graphics_card.name
        elif session and hasattr(product, 'graphics_card_id') and product.graphics_card_id:
            graphics_card = session.get(GraphicsCard, product.graphics_card_id)
            if graphics_card:
                result["graphics_card_name"] = graphics_card.name

    if hasattr(product, 'specifications') and product.specifications:
        try:
            result["specifications"] = json.loads(product.specifications)
        except:
            result["specifications"] = {}
    else:
        result["specifications"] = {}

    return result
