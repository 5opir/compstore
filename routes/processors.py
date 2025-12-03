from fastapi import APIRouter, HTTPException, status, Depends
from sqlmodel import Session, select
import json
from database.connection import get_session
from models.processor import Processor, ProcessorCreate

processor_router = APIRouter(tags=["Processors"])


# Создание процессора
@processor_router.post("/")
async def create_processor(processor: ProcessorCreate, session: Session = Depends(get_session)):
    try:
        processor_data = processor.dict()
        processor_data['specifications'] = json.dumps(processor.specifications)

        db_processor = Processor(**processor_data)
        session.add(db_processor)
        session.commit()
        session.refresh(db_processor)

        db_processor.specifications = json.loads(db_processor.specifications)
        return {"message": "Процессор создан", "processor": db_processor}
    except Exception as e:
        print(f"Ошибка при создании процессора: {e}")
        raise HTTPException(status_code=500, detail=f"Ошибка сервера: {str(e)}")


# Получение всех процессоров
@processor_router.get("/")
async def get_all_processors(session: Session = Depends(get_session)):
    processors = session.exec(select(Processor)).all()
    for proc in processors:
        proc.specifications = json.loads(proc.specifications)
    return processors


# Получение процессора по ID
@processor_router.get("/{processor_id}")
async def get_processor(processor_id: int, session: Session = Depends(get_session)):
    processor = session.get(Processor, processor_id)
    if not processor:
        raise HTTPException(status_code=404, detail="Процессор не найден")

    processor.specifications = json.loads(processor.specifications)
    return processor


# Обновление процессора
@processor_router.put("/{processor_id}")
async def update_processor(processor_id: int, processor_data: dict, session: Session = Depends(get_session)):
    db_processor = session.get(Processor, processor_id)
    if not db_processor:
        raise HTTPException(status_code=404, detail="Процессор не найден")

    update_data = {k: v for k, v in processor_data.items() if v is not None}

    if 'specifications' in update_data:
        update_data['specifications'] = json.dumps(update_data['specifications'])

    for field, value in update_data.items():
        setattr(db_processor, field, value)

    session.add(db_processor)
    session.commit()
    session.refresh(db_processor)

    db_processor.specifications = json.loads(db_processor.specifications)
    return {"message": "Процессор обновлен", "processor": db_processor}


# Удаление процессора
@processor_router.delete("/{processor_id}")
async def delete_processor(processor_id: int, session: Session = Depends(get_session)):
    processor = session.get(Processor, processor_id)
    if not processor:
        raise HTTPException(status_code=404, detail="Процессор не найден")

    session.delete(processor)
    session.commit()
    return {"message": "Процессор удален"}


# Поиск процессоров
@processor_router.get("/search/")
async def search_processors(
        brand: str = None,
        socket: str = None,
        min_cores: int = None,
        max_price: float = None,
        session: Session = Depends(get_session)
):
    query = select(Processor)

    if brand:
        query = query.where(Processor.brand == brand)
    if socket:
        query = query.where(Processor.socket == socket)
    if min_cores is not None:
        query = query.where(Processor.cores >= min_cores)
    if max_price is not None:
        query = query.where(Processor.price <= max_price)

    processors = session.exec(query).all()

    return processors