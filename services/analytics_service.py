# services/analytics_service.py
"""
Сервис аналитики для админ-панели.
Предоставляет статистику по продажам, популярным товарам, пользователям и взаимодействиям.
"""
from sqlmodel import Session, select, func
from models.interaction import UserInteraction
from models.cart import Cart, CartItem
from models.users import User
from models.processor import Processor
from models.motherboard import Motherboard
from models.graphics_card import GraphicsCard
from models.computer import Computer
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
from collections import defaultdict

MODEL_MAP = {
    'processor': Processor,
    'motherboard': Motherboard,
    'graphics_card': GraphicsCard,
    'computer': Computer
}


def get_popular_items(session: Session, limit: int = 10, days: int = 30) -> List[Dict[str, Any]]:
    cutoff_date = datetime.utcnow() - timedelta(days=days)

    # Получаем взаимодействия с покупками и добавлением в корзину
    interactions = session.exec(
        select(UserInteraction).where(
            UserInteraction.timestamp >= cutoff_date,
            UserInteraction.interaction_type.in_(['purchase', 'add_to_cart'])
        )
    ).all()

    # Агрегируем по товарам
    item_scores = defaultdict(lambda: {'views': 0, 'add_to_cart': 0, 'purchases': 0, 'score': 0})

    weights = {
        'view': 1,
        'add_to_cart': 3,
        'purchase': 5
    }

    # Считаем все взаимодействия за период
    all_interactions = session.exec(
        select(UserInteraction).where(
            UserInteraction.timestamp >= cutoff_date
        )
    ).all()

    for inter in all_interactions:
        key = (inter.item_type, inter.item_id)
        # Инициализируем ключи если их нет
        if inter.interaction_type not in item_scores[key]:
            item_scores[key][inter.interaction_type] = 0
        item_scores[key][inter.interaction_type] += 1
        item_scores[key]['score'] += weights.get(inter.interaction_type, 0)

    # Сортируем по скорингу
    sorted_items = sorted(
        item_scores.items(),
        key=lambda x: x[1]['score'],
        reverse=True
    )[:limit]

    result = []
    for (item_type, item_id), stats in sorted_items:
        model = MODEL_MAP.get(item_type)
        if not model:
            continue

        product = session.get(model, item_id)
        if not product:
            continue

        result.append({
            'id': item_id,
            'type': item_type,
            'name': getattr(product, 'name', 'Unknown'),
            'price': getattr(product, 'price', 0),
            'in_stock': getattr(product, 'in_stock', True),
            'image_url': getattr(product, 'image_url', None),
            'stats': stats
        })

    return result


def get_sales_statistics(session: Session, days: int = 30) -> Dict[str, Any]:
    """
    Получить статистику продаж за период.
    
    Args:
        session: Сессия базы данных
        days: Период анализа в днях
    
    Returns:
        Словарь со статистикой продаж
    """
    cutoff_date = datetime.utcnow() - timedelta(days=days)
    
    # Получаем покупки за период
    purchases = session.exec(
        select(UserInteraction).where(
            UserInteraction.timestamp >= cutoff_date,
            UserInteraction.interaction_type == 'purchase'
        )
    ).all()
    
    # Агрегируем по типам товаров
    category_stats = defaultdict(lambda: {'count': 0, 'revenue': 0})
    
    for purchase in purchases:
        model = MODEL_MAP.get(purchase.item_type)
        if not model:
            continue
        
        product = session.get(model, purchase.item_id)
        if not product:
            continue
        
        price = getattr(product, 'price', 0)
        category_stats[purchase.item_type]['count'] += 1
        category_stats[purchase.item_type]['revenue'] += price
    
    # Общая статистика
    total_revenue = sum(stats['revenue'] for stats in category_stats.values())
    total_sales = sum(stats['count'] for stats in category_stats.values())
    
    # Статистика по корзинам
    carts = session.exec(select(Cart)).all()
    total_cart_value = sum(cart.total_price for cart in carts)
    total_cart_items = sum(cart.item_count for cart in carts)
    
    return {
        'period_days': days,
        'total_sales': total_sales,
        'total_revenue': round(total_revenue, 2),
        'average_order_value': round(total_revenue / max(total_sales, 1), 2),
        'cart_statistics': {
            'total_carts': len(carts),
            'total_cart_value': round(total_cart_value, 2),
            'total_items': total_cart_items,
            'average_cart_value': round(total_cart_value / max(len(carts), 1), 2)
        },
        'by_category': {
            cat: {
                'sales': stats['count'],
                'revenue': round(stats['revenue'], 2)
            }
            for cat, stats in category_stats.items()
        }
    }


def get_user_statistics(session: Session) -> Dict[str, Any]:
    """
    Получить статистику по пользователям.

    Returns:
        Словарь со статистикой пользователей
    """
    all_users = session.exec(select(User)).all()

    active_users = [u for u in all_users if u.is_active]
    admin_users = [u for u in all_users if u.is_admin]

    # Пользователи с покупками
    users_with_purchases = session.exec(
        select(UserInteraction.user_id).distinct().where(
            UserInteraction.interaction_type == 'purchase'
        )
    ).all()

    # Новые пользователи (считаем всех, т.к. нет поля created_at)
    new_users_count = len(all_users)

    return {
        'total_users': len(all_users),
        'active_users': len(active_users),
        'admin_users': len(admin_users),
        'users_with_purchases': len(users_with_purchases),
        'new_users_last_30_days': new_users_count,
        'conversion_rate': round(len(users_with_purchases) / max(len(all_users), 1) * 100, 2)
    }


def get_interaction_statistics(session: Session, days: int = 7) -> Dict[str, Any]:
    """
    Получить статистику взаимодействий.
    
    Args:
        session: Сессия базы данных
        days: Период анализа в днях
    
    Returns:
        Словарь со статистикой взаимодействий
    """
    cutoff_date = datetime.utcnow() - timedelta(days=days)
    
    interactions = session.exec(
        select(UserInteraction).where(
            UserInteraction.timestamp >= cutoff_date
        )
    ).all()
    
    # По типам
    by_type = defaultdict(int)
    for inter in interactions:
        by_type[inter.interaction_type] += 1
    
    # По категориям
    by_category = defaultdict(int)
    for inter in interactions:
        by_category[inter.item_type] += 1
    
    # По дням
    by_day = defaultdict(int)
    for inter in interactions:
        day = inter.timestamp.date().isoformat()
        by_day[day] += 1
    
    return {
        'period_days': days,
        'total_interactions': len(interactions),
        'by_type': dict(by_type),
        'by_category': dict(by_category),
        'by_day': dict(sorted(by_day.items()))
    }


def get_inventory_status(session: Session) -> Dict[str, Any]:
    """
    Получить статус запасов товаров.
    
    Returns:
        Словарь со статусом запасов
    """
    inventory = {}
    
    for item_type, model in MODEL_MAP.items():
        items = session.exec(select(model)).all()
        
        in_stock = [i for i in items if getattr(i, 'in_stock', False)]
        low_stock = [i for i in items if getattr(i, 'stock_quantity', 0) < 5]
        out_of_stock = [i for i in items if not getattr(i, 'in_stock', True)]
        
        inventory[item_type] = {
            'total': len(items),
            'in_stock': len(in_stock),
            'low_stock': len(low_stock),
            'out_of_stock': len(out_of_stock),
            'total_value': round(sum(getattr(i, 'price', 0) * getattr(i, 'stock_quantity', 0) for i in items), 2)
        }
    
    return {
        'summary': {
            'total_items': sum(stats['total'] for stats in inventory.values()),
            'in_stock': sum(stats['in_stock'] for stats in inventory.values()),
            'low_stock': sum(stats['low_stock'] for stats in inventory.values()),
            'out_of_stock': sum(stats['out_of_stock'] for stats in inventory.values()),
            'total_inventory_value': round(sum(stats['total_value'] for stats in inventory.values()), 2)
        },
        'by_category': inventory
    }


def get_dashboard_summary(session: Session) -> Dict[str, Any]:
    """
    Получить краткую сводку для дашборда.

    Returns:
        Словарь с основными метриками
    """
    try:
        # Последние 7 дней
        interaction_stats = get_interaction_statistics(session, days=7)
    except Exception as e:
        print(f"Error in get_interaction_statistics: {e}")
        interaction_stats = {'total_interactions': 0}

    try:
        # Последние 30 дней для продаж
        sales_stats = get_sales_statistics(session, days=30)
    except Exception as e:
        print(f"Error in get_sales_statistics: {e}")
        sales_stats = {'total_sales': 0, 'total_revenue': 0}

    try:
        # Пользователи
        user_stats = get_user_statistics(session)
    except Exception as e:
        print(f"Error in get_user_statistics: {e}")
        user_stats = {'total_users': 0, 'conversion_rate': 0}

    try:
        # Запасы
        inventory_stats = get_inventory_status(session)
    except Exception as e:
        print(f"Error in get_inventory_status: {e}")
        inventory_stats = {'summary': {'low_stock': 0}}

    try:
        # Популярные товары - отключаем на время отладки
        # popular_items = get_popular_items(session, limit=5, days=30)
        popular_items = []
    except Exception as e:
        print(f"Error in get_popular_items: {e}")
        popular_items = []

    return {
        'interactions_last_7_days': interaction_stats.get('total_interactions', 0),
        'sales_last_30_days': sales_stats.get('total_sales', 0),
        'revenue_last_30_days': sales_stats.get('total_revenue', 0),
        'total_users': user_stats.get('total_users', 0),
        'conversion_rate': user_stats.get('conversion_rate', 0),
        'low_stock_items': inventory_stats.get('summary', {}).get('low_stock', 0),
        'popular_items': popular_items
    }


def get_analytics_by_category(session: Session, days: int = 30) -> Dict[str, Any]:
    """
    Получить аналитику популярности товаров по категориям.
    
    Args:
        session: Сессия базы данных
        days: Период анализа в днях
        
    Returns:
        Словарь с аналитикой по категориям
    """
    cutoff_date = datetime.utcnow() - timedelta(days=days)

    # Получаем все взаимодействия за период
    interactions = session.exec(
        select(UserInteraction).where(
            UserInteraction.timestamp >= cutoff_date
        )
    ).all()

    # Агрегируем по категориям и товарам
    category_data = defaultdict(lambda: {
        'total_interactions': 0,
        'views': 0,
        'add_to_cart': 0,
        'purchases': 0,
        'items': defaultdict(lambda: {'views': 0, 'add_to_cart': 0, 'purchases': 0, 'score': 0})
    })

    weights = {
        'view': 1,
        'add_to_cart': 3,
        'purchase': 5
    }

    for inter in interactions:
        cat = inter.item_type
        
        # Инициализируем ключи если их нет
        if inter.interaction_type not in category_data[cat]:
            category_data[cat][inter.interaction_type] = 0
        if inter.interaction_type not in category_data[cat]['items'][inter.item_id]:
            category_data[cat]['items'][inter.item_id][inter.interaction_type] = 0
        
        category_data[cat]['total_interactions'] += 1
        category_data[cat][inter.interaction_type] += 1

        item_key = inter.item_id
        category_data[cat]['items'][item_key][inter.interaction_type] += 1
        category_data[cat]['items'][item_key]['score'] += weights.get(inter.interaction_type, 0)

    # Получаем детали товаров для каждой категории
    result = {}
    for cat, data in category_data.items():
        model = MODEL_MAP.get(cat)
        if not model:
            continue

        # Сортируем товары по популярности
        sorted_items = sorted(
            data['items'].items(),
            key=lambda x: x[1]['score'],
            reverse=True
        )[:10]  # Топ-10 товаров в категории

        popular_items_list = []
        for item_id, stats in sorted_items:
            product = session.get(model, item_id)
            if product:
                popular_items_list.append({
                    'id': item_id,
                    'name': getattr(product, 'name', 'Unknown'),
                    'price': getattr(product, 'price', 0),
                    'in_stock': getattr(product, 'in_stock', True),
                    'stats': stats
                })
        
        result[cat] = {
            'total_interactions': data['total_interactions'],
            'views': data['views'],
            'add_to_cart': data['add_to_cart'],
            'purchases': data['purchases'],
            'popular_items': popular_items_list
        }
    
    return result
