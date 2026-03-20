# routes/interactions.py (for CRUD on experimental data)
from fastapi import APIRouter, HTTPException, Depends
from sqlmodel import Session, select
from datetime import datetime
from database.connection import get_session
from models.interaction import UserInteraction
interaction_router = APIRouter(tags=["Interactions"])
@interaction_router.post("/")
async def create_interaction(inter: UserInteraction, session: Session = Depends(get_session)):
    if not inter.timestamp:
        inter.timestamp = datetime.utcnow()
    session.add(inter)
    session.commit()
    session.refresh(inter)
    return inter
@interaction_router.get("/")
async def get_interactions(session: Session = Depends(get_session)):
    interactions = session.exec(select(UserInteraction)).all()
    return interactions
@interaction_router.get("/{inter_id}")
async def get_interaction(inter_id: int, session: Session = Depends(get_session)):
    inter = session.get(UserInteraction, inter_id)
    if not inter:
        raise HTTPException(status_code=404, detail="Interaction not found")
    return inter
@interaction_router.put("/{inter_id}")
async def update_interaction(inter_id: int, update_data: dict, session: Session = Depends(get_session)):
    inter = session.get(UserInteraction, inter_id)
    if not inter:
        raise HTTPException(status_code=404, detail="Interaction not found")
    for key, value in update_data.items():
        if hasattr(inter, key):
            setattr(inter, key, value)
    session.add(inter)
    session.commit()
    session.refresh(inter)
    return inter
@interaction_router.delete("/{inter_id}")
async def delete_interaction(inter_id: int, session: Session = Depends(get_session)):
    inter = session.get(UserInteraction, inter_id)
    if not inter:
        raise HTTPException(status_code=404, detail="Interaction not found")
    session.delete(inter)
    session.commit()
    return {"message": "Interaction deleted"}