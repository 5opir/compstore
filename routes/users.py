from fastapi import APIRouter, HTTPException, status, Depends
from sqlmodel import Session, select
from database.connection import get_session
from models.users import User, UserCreate, UserLogin, UserUpdate

user_router = APIRouter(tags=["Users"])


# Создание пользователя
@user_router.post("/signup")
async def signup(user: UserCreate, session: Session = Depends(get_session)):
    existing_user = session.exec(select(User).where(User.email == user.email)).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Пользователь с таким email уже существует"
        )

    db_user = User(
        email=user.email,
        username=user.username,
        full_name=user.full_name,
        password=user.password
    )

    session.add(db_user)
    session.commit()
    session.refresh(db_user)
    return {"message": "Пользователь успешно зарегистрирован", "user_id": db_user.id}


# Вход пользователя
@user_router.post("/login")
async def login(user: UserLogin, session: Session = Depends(get_session)):
    db_user = session.exec(select(User).where(User.email == user.email)).first()

    if not db_user or db_user.password != user.password:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неверный email или пароль"
        )

    return {"message": "Успешный вход", "user": db_user}


# Получение всех пользователей (только для админов)
@user_router.get("/")
async def get_all_users(session: Session = Depends(get_session)):
    users = session.exec(select(User)).all()
    return users


# Получение пользователя по ID
@user_router.get("/{user_id}")
async def get_user(user_id: int, session: Session = Depends(get_session)):
    user = session.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")
    return user


# Обновление пользователя
@user_router.put("/{user_id}")
async def update_user(user_id: int, user_data: UserUpdate, session: Session = Depends(get_session)):
    db_user = session.get(User, user_id)
    if not db_user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")

    update_data = user_data.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(db_user, field, value)

    session.add(db_user)
    session.commit()
    session.refresh(db_user)
    return {"message": "Пользователь обновлен", "user": db_user}


# Удаление пользователя
@user_router.delete("/{user_id}")
async def delete_user(user_id: int, session: Session = Depends(get_session)):
    user = session.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")

    session.delete(user)
    session.commit()
    return {"message": "Пользователь удален"}