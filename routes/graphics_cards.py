from fastapi import APIRouter, HTTPException, status, Depends
from sqlmodel import Session, select
import json
from database.connection import get_session
from models.graphics_card import GraphicsCard, GraphicsCardCreate

graphics_card_router = APIRouter(tags=["Graphics Cards"])


# Создание видеокарты
@graphics_card_router.post("/")
async def create_graphics_card(graphics_card: GraphicsCardCreate, session: Session = Depends(get_session)):
    graphics_card_data = graphics_card.dict()
    graphics_card_data['specifications'] = json.dumps(graphics_card.specifications)

    db_graphics_card = GraphicsCard(**graphics_card_data)
    session.add(db_graphics_card)
    session.commit()
    session.refresh(db_graphics_card)

    db_graphics_card.specifications = json.loads(db_graphics_card.specifications)
    return {"message": "Видеокарта создана", "graphics_card": db_graphics_card}


# Получение всех видеокарт
@graphics_card_router.get("/")
async def get_all_graphics_cards(session: Session = Depends(get_session)):
    graphics_cards = session.exec(select(GraphicsCard)).all()
    for gpu in graphics_cards:
        gpu.specifications = json.loads(gpu.specifications)
    return graphics_cards


# Получение видеокарты по ID
@graphics_card_router.get("/{graphics_card_id}")
async def get_graphics_card(graphics_card_id: int, session: Session = Depends(get_session)):
    graphics_card = session.get(GraphicsCard, graphics_card_id)
    if not graphics_card:
        raise HTTPException(status_code=404, detail="Видеокарта не найдена")

    graphics_card.specifications = json.loads(graphics_card.specifications)
    return graphics_card


# Обновление видеокарты
@graphics_card_router.put("/{graphics_card_id}")
async def update_graphics_card(graphics_card_id: int, graphics_card_data: dict,
                               session: Session = Depends(get_session)):
    db_graphics_card = session.get(GraphicsCard, graphics_card_id)
    if not db_graphics_card:
        raise HTTPException(status_code=404, detail="Видеокарта не найдена")

    update_data = {k: v for k, v in graphics_card_data.items() if v is not None}

    if 'specifications' in update_data:
        update_data['specifications'] = json.dumps(update_data['specifications'])

    for field, value in update_data.items():
        setattr(db_graphics_card, field, value)

    session.add(db_graphics_card)
    session.commit()
    session.refresh(db_graphics_card)

    db_graphics_card.specifications = json.loads(db_graphics_card.specifications)
    return {"message": "Видеокарта обновлена", "graphics_card": db_graphics_card}


# Удаление видеокарты
@graphics_card_router.delete("/{graphics_card_id}")
async def delete_graphics_card(graphics_card_id: int, session: Session = Depends(get_session)):
    graphics_card = session.get(GraphicsCard, graphics_card_id)
    if not graphics_card:
        raise HTTPException(status_code=404, detail="Видеокарта не найдена")

    session.delete(graphics_card)
    session.commit()
    return {"message": "Видеокарта удалена"}


# Поиск видеокарт
@graphics_card_router.get("/search/")
async def search_graphics_cards(
        brand: str = None,
        min_memory: int = None,
        max_price: float = None,
        session: Session = Depends(get_session)
):
    query = select(GraphicsCard)

    if brand:
        query = query.where(GraphicsCard.brand == brand)
    if min_memory is not None:
        query = query.where(GraphicsCard.memory_size >= min_memory)
    if max_price is not None:
        query = query.where(GraphicsCard.price <= max_price)

    graphics_cards = session.exec(query).all()
    for gpu in graphics_cards:
        gpu.specifications = json.loads(gpu.specifications)

    return graphics_cards