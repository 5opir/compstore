from fastapi import APIRouter, HTTPException, status, Depends
from sqlmodel import Session, select, SQLModel, Field
from typing import Optional, List
from datetime import datetime
from database.connection import get_session

ml_experimental_data_router = APIRouter(tags=["ML Experimental Data"])

class MLExperimentalDataBase(SQLModel):
    user_id: Optional[int] = None
    username: Optional[str] = None
    item_id: Optional[int] = None
    item_type: Optional[str] = None
    item_name: Optional[str] = None
    item_brand: Optional[str] = None
    item_price: Optional[float] = None
    action_type: Optional[str] = None
    interest_score: Optional[float] = None
    recommendation_score: Optional[float] = None
    similarity_score: Optional[float] = None
    features_vector: Optional[str] = None
    timestamp: Optional[datetime] = None
    created_at: Optional[datetime] = None

class MLExperimentalData(MLExperimentalDataBase, table=True):
    __tablename__ = "ml_experimental_data"  # Точное имя твоей таблицы
    id: Optional[int] = Field(default=None, primary_key=True)

class MLExperimentalDataCreate(MLExperimentalDataBase):
    pass

class MLExperimentalDataUpdate(SQLModel):
    user_id: Optional[int] = None
    username: Optional[str] = None
    item_id: Optional[int] = None
    item_type: Optional[str] = None
    item_name: Optional[str] = None
    item_brand: Optional[str] = None
    item_price: Optional[float] = None
    action_type: Optional[str] = None
    interest_score: Optional[float] = None
    recommendation_score: Optional[float] = None
    similarity_score: Optional[float] = None
    features_vector: Optional[str] = None
    timestamp: Optional[datetime] = None
    created_at: Optional[datetime] = None

# Создание записи
@ml_experimental_data_router.post("/")
async def create_ml_experimental_data(
    data: MLExperimentalDataCreate,
    session: Session = Depends(get_session)
):
    db_data = MLExperimentalData.from_orm(data)
    db_data.created_at = datetime.utcnow()  # Устанавливаем created_at, если не указано
    if db_data.timestamp is None:
        db_data.timestamp = datetime.utcnow()
    session.add(db_data)
    session.commit()
    session.refresh(db_data)
    return {"message": "Запись создана", "data": db_data}

# Получение всех записей
@ml_experimental_data_router.get("/")
async def get_all_ml_experimental_data(session: Session = Depends(get_session)):
    data_list = session.exec(select(MLExperimentalData)).all()
    return data_list

# Получение записи по ID
@ml_experimental_data_router.get("/{data_id}")
async def get_ml_experimental_data(data_id: int, session: Session = Depends(get_session)):
    data = session.get(MLExperimentalData, data_id)
    if not data:
        raise HTTPException(status_code=404, detail="Запись не найдена")
    return data

# Обновление записи
@ml_experimental_data_router.put("/{data_id}")
async def update_ml_experimental_data(
    data_id: int,
    update_data: MLExperimentalDataUpdate,
    session: Session = Depends(get_session)
):
    db_data = session.get(MLExperimentalData, data_id)
    if not db_data:
        raise HTTPException(status_code=404, detail="Запись не найдена")
    update_dict = update_data.dict(exclude_unset=True)
    for key, value in update_dict.items():
        setattr(db_data, key, value)
    session.add(db_data)
    session.commit()
    session.refresh(db_data)
    return {"message": "Запись обновлена", "data": db_data}

# Удаление записи
@ml_experimental_data_router.delete("/{data_id}")
async def delete_ml_experimental_data(data_id: int, session: Session = Depends(get_session)):
    data = session.get(MLExperimentalData, data_id)
    if not data:
        raise HTTPException(status_code=404, detail="Запись не найдена")
    session.delete(data)
    session.commit()
    return {"message": "Запись удалена"}

# Поиск записей (опционально, по аналогии с computers)
@ml_experimental_data_router.get("/search/")
async def search_ml_experimental_data(
    user_id: Optional[int] = None,
    item_type: Optional[str] = None,
    action_type: Optional[str] = None,
    min_interest_score: Optional[float] = None,
    session: Session = Depends(get_session)
):
    query = select(MLExperimentalData)
    if user_id is not None:
        query = query.where(MLExperimentalData.user_id == user_id)
    if item_type is not None:
        query = query.where(MLExperimentalData.item_type == item_type)
    if action_type is not None:
        query = query.where(MLExperimentalData.action_type == action_type)
    if min_interest_score is not None:
        query = query.where(MLExperimentalData.interest_score >= min_interest_score)
    data_list = session.exec(query).all()
    return data_list