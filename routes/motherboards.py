from fastapi import APIRouter, HTTPException, status, Depends
from sqlmodel import Session, select
import json
from database.connection import get_session
from models.motherboard import Motherboard, MotherboardCreate, MotherboardUpdate

motherboard_router = APIRouter(tags=["Motherboards"])


# Создание материнской платы
@motherboard_router.post("/")
async def create_motherboard(motherboard: MotherboardCreate, session: Session = Depends(get_session)):
    motherboard_data = motherboard.dict()
    motherboard_data['specifications'] = json.dumps(motherboard.specifications)

    db_motherboard = Motherboard(**motherboard_data)
    session.add(db_motherboard)
    session.commit()
    session.refresh(db_motherboard)

    db_motherboard.specifications = json.loads(db_motherboard.specifications)
    return {"message": "Материнская плата создана", "motherboard": db_motherboard}


# Получение всех материнских плат
@motherboard_router.get("/")
async def get_all_motherboards(session: Session = Depends(get_session)):
    motherboards = session.exec(select(Motherboard)).all()
    for mb in motherboards:
        mb.specifications = json.loads(mb.specifications)
    return motherboards


# Получение материнской платы по ID
@motherboard_router.get("/{motherboard_id}")
async def get_motherboard(motherboard_id: int, session: Session = Depends(get_session)):
    motherboard = session.get(Motherboard, motherboard_id)
    if not motherboard:
        raise HTTPException(status_code=404, detail="Материнская плата не найдена")

    motherboard.specifications = json.loads(motherboard.specifications)
    return motherboard


# Обновление материнской платы
@motherboard_router.put("/{motherboard_id}")
async def update_motherboard(motherboard_id: int, motherboard_data: MotherboardUpdate,
                             session: Session = Depends(get_session)):
    db_motherboard = session.get(Motherboard, motherboard_id)
    if not db_motherboard:
        raise HTTPException(status_code=404, detail="Материнская плата не найдена")

    update_data = motherboard_data.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(db_motherboard, field, value)

    session.add(db_motherboard)
    session.commit()
    session.refresh(db_motherboard)

    db_motherboard.specifications = json.loads(db_motherboard.specifications)
    return {"message": "Материнская плата обновлена", "motherboard": db_motherboard}


# Удаление материнской платы
@motherboard_router.delete("/{motherboard_id}")
async def delete_motherboard(motherboard_id: int, session: Session = Depends(get_session)):
    motherboard = session.get(Motherboard, motherboard_id)
    if not motherboard:
        raise HTTPException(status_code=404, detail="Материнская плата не найдена")

    session.delete(motherboard)
    session.commit()
    return {"message": "Материнская плата удалена"}


# Поиск материнских плат по параметрам
@motherboard_router.get("/search/")
async def search_motherboards(
        brand: str = None,
        socket: str = None,
        min_price: float = None,
        max_price: float = None,
        session: Session = Depends(get_session)
):
    query = select(Motherboard)

    if brand:
        query = query.where(Motherboard.brand == brand)
    if socket:
        query = query.where(Motherboard.socket == socket)
    if min_price is not None:
        query = query.where(Motherboard.price >= min_price)
    if max_price is not None:
        query = query.where(Motherboard.price <= max_price)

    motherboards = session.exec(query).all()
    for mb in motherboards:
        mb.specifications = json.loads(mb.specifications)

    return motherboards