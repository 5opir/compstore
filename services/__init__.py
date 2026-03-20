# services/__init__.py
from .recommendation_service import (
    get_similar_items,
    get_personal_recommendations,
    get_cart_recommendations,
    convert_product_for_display,
    extract_item_features,
    get_user_category_preferences
)

from .ml_recommendation_service import (
    train_model,
    get_personal_recommendations_ml,
    get_cart_recommendations_ml,
    get_similar_items_ml
)

__all__ = [
    # Алгоритмические рекомендации
    'get_similar_items',
    'get_personal_recommendations',
    'get_cart_recommendations',
    'convert_product_for_display',
    'extract_item_features',
    'get_user_category_preferences',
    # ML-рекомендации
    'train_model',
    'get_personal_recommendations_ml',
    'get_cart_recommendations_ml',
    'get_similar_items_ml'
]
