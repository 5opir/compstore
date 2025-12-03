from fastapi import APIRouter, HTTPException, status, Depends
from sqlmodel import Session, select
import json
from database.connection import get_session
from models.computer import Computer, ComputerCreate
from models.motherboard import Motherboard
from models.processor import Processor
from models.graphics_card import GraphicsCard

computer_router = APIRouter(tags=["Computers"])


# Создание компьютера
@computer_router.post("/")
async def create_computer(computer: ComputerCreate, session: Session = Depends(get_session)):
    # Проверяем существование компонентов
    motherboard = session.get(Motherboard, computer.motherboard_id)
    processor = session.get(Processor, computer.processor_id)
    graphics_card = session.get(GraphicsCard, computer.graphics_card_id)

    if not motherboard:
        raise HTTPException(status_code=404, detail="Материнская плата не найдена")
    if not processor:
        raise HTTPException(status_code=404, detail="Процессор не найден")
    if not graphics_card:
        raise HTTPException(status_code=404, detail="Видеокарта не найдена")

    computer_data = computer.dict()
    computer_data['specifications'] = json.dumps(computer.specifications)

    db_computer = Computer(**computer_data)
    session.add(db_computer)
    session.commit()
    session.refresh(db_computer)

    db_computer.specifications = json.loads(db_computer.specifications)
    return {"message": "Компьютер создан", "computer": db_computer}


# Получение всех компьютеров
@computer_router.get("/")
async def get_all_computers(session: Session = Depends(get_session)):
    computers = session.exec(select(Computer)).all()
    for comp in computers:
        comp.specifications = json.loads(comp.specifications)
    return computers


# Получение компьютера по ID
@computer_router.get("/{computer_id}")
async def get_computer(computer_id: int, session: Session = Depends(get_session)):
    computer = session.get(Computer, computer_id)
    if not computer:
        raise HTTPException(status_code=404, detail="Компьютер не найден")

    computer.specifications = json.loads(computer.specifications)

    # Получаем связанные компоненты
    computer.motherboard = session.get(Motherboard, computer.motherboard_id)
    computer.processor = session.get(Processor, computer.processor_id)
    computer.graphics_card = session.get(GraphicsCard, computer.graphics_card_id)

    return computer


# Обновление компьютера
@computer_router.put("/{computer_id}")
async def update_computer(computer_id: int, computer_data: dict, session: Session = Depends(get_session)):
    db_computer = session.get(Computer, computer_id)
    if not db_computer:
        raise HTTPException(status_code=404, detail="Компьютер не найден")

    update_data = {k: v for k, v in computer_data.items() if v is not None}

    # Проверяем новые компоненты если они указаны
    if 'motherboard_id' in update_data:
        motherboard = session.get(Motherboard, update_data['motherboard_id'])
        if not motherboard:
            raise HTTPException(status_code=404, detail="Новая материнская плата не найдена")

    if 'processor_id' in update_data:
        processor = session.get(Processor, update_data['processor_id'])
        if not processor:
            raise HTTPException(status_code=404, detail="Новый процессор не найден")

    if 'graphics_card_id' in update_data:
        graphics_card = session.get(GraphicsCard, update_data['graphics_card_id'])
        if not graphics_card:
            raise HTTPException(status_code=404, detail="Новая видеокарта не найдена")

    if 'specifications' in update_data:
        update_data['specifications'] = json.dumps(update_data['specifications'])

    for field, value in update_data.items():
        setattr(db_computer, field, value)

    session.add(db_computer)
    session.commit()
    session.refresh(db_computer)

    db_computer.specifications = json.loads(db_computer.specifications)
    return {"message": "Компьютер обновлен", "computer": db_computer}


# Удаление компьютера
@computer_router.delete("/{computer_id}")
async def delete_computer(computer_id: int, session: Session = Depends(get_session)):
    computer = session.get(Computer, computer_id)
    if not computer:
        raise HTTPException(status_code=404, detail="Компьютер не найден")

    session.delete(computer)
    session.commit()
    return {"message": "Компьютер удален"}


# Поиск компьютеров
@computer_router.get("/search/")
async def search_computers(
        min_price: float = None,
        max_price: float = None,
        min_ram: int = None,
        min_storage: int = None,
        session: Session = Depends(get_session)
):
    query = select(Computer)

    if min_price is not None:
        query = query.where(Computer.price >= min_price)
    if max_price is not None:
        query = query.where(Computer.price <= max_price)
    if min_ram is not None:
        query = query.where(Computer.ram_size >= min_ram)
    if min_storage is not None:
        query = query.where(Computer.storage_size >= min_storage)

    computers = session.exec(query).all()
    for comp in computers:
        comp.specifications = json.loads(comp.specifications)

    return computers