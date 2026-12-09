from pathlib import Path
import uuid
from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel, EmailStr
from sqlalchemy.orm import Session
from sqlalchemy import desc
from .database import Base, engine, get_db
from .models import User, Conversation, Message
from .auth import hash_password, verify_password, make_token, current_user
from .ai import chat_answer, diagnose_image
from .config import ROOT, UPLOAD_DIR

Base.metadata.create_all(bind=engine)
app = FastAPI(title="AgriCare AI API", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=False, allow_methods=["*"], allow_headers=["*"])

class RegisterIn(BaseModel):
    name: str
    email: EmailStr
    password: str

class LoginIn(BaseModel):
    email: EmailStr
    password: str

class ChatIn(BaseModel):
    message: str
    crop: str = "Other crops"
    district: str = ""
    language: str = "English"
    conversation_id: int | None = None

@app.get("/api/health")
def health():
    return {"status":"ok","service":"AgriCare AI"}

@app.post("/api/auth/register")
def register(data: RegisterIn, db: Session = Depends(get_db)):
    if len(data.password) < 8:
        raise HTTPException(400, "Password must contain at least 8 characters")
    if db.query(User).filter(User.email == data.email.lower()).first():
        raise HTTPException(409, "Email is already registered")
    user = User(name=data.name.strip(), email=data.email.lower(), password_hash=hash_password(data.password))
    db.add(user); db.commit(); db.refresh(user)
    return {"access_token":make_token(user.id),"token_type":"bearer","user":{"id":user.id,"name":user.name,"email":user.email}}

@app.post("/api/auth/login")
def login(data: LoginIn, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == data.email.lower()).first()
    if not user or not verify_password(data.password, user.password_hash):
        raise HTTPException(401, "Email or password is incorrect")
    return {"access_token":make_token(user.id),"token_type":"bearer","user":{"id":user.id,"name":user.name,"email":user.email}}

@app.get("/api/auth/me")
def me(user: User = Depends(current_user)):
    return {"id":user.id,"name":user.name,"email":user.email}

def save_message(db, conversation, role, content, image_name=None):
    row = Message(conversation_id=conversation.id, role=role, content=content, image_name=image_name)
    db.add(row); db.commit(); db.refresh(row)
    return row

@app.post("/api/chat")
def chat(data: ChatIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    if not data.message.strip():
        raise HTTPException(400, "Message cannot be empty")
    conversation = db.get(Conversation, data.conversation_id) if data.conversation_id else None
    if conversation and conversation.user_id != user.id:
        raise HTTPException(404, "Conversation not found")
    if not conversation:
        conversation = Conversation(user_id=user.id, title=data.message[:65])
        db.add(conversation); db.commit(); db.refresh(conversation)
    history = [{"role":m.role,"content":m.content} for m in conversation.messages[-8:]]
    save_message(db, conversation, "user", data.message)
    try:
        answer, sources = chat_answer(data.message, data.crop, data.district, data.language, history)
    except Exception as exc:
        raise HTTPException(502, str(exc))
    save_message(db, conversation, "assistant", answer)
    return {"conversation_id":conversation.id,"answer":answer,"sources":sources}

@app.post("/api/diagnose")
async def diagnose(image: UploadFile = File(...), crop: str = Form(...), district: str = Form(""), symptoms: str = Form(""), language: str = Form("English"), conversation_id: int | None = Form(None), db: Session = Depends(get_db), user: User = Depends(current_user)):
    allowed = {"image/jpeg","image/png","image/webp"}
    if image.content_type not in allowed:
        raise HTTPException(400, "Please upload JPG, PNG or WEBP")
    content = await image.read()
    if len(content) > 8 * 1024 * 1024:
        raise HTTPException(413, "Image must be smaller than 8 MB")
    try:
        from PIL import Image
        from io import BytesIO
        with Image.open(BytesIO(content)) as im:
            if im.width * im.height > 20_000_000:
                raise HTTPException(400, "Image dimensions are too large")
            im.verify()
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(400, "The uploaded file is not a valid image")
    conversation = db.get(Conversation, conversation_id) if conversation_id else None
    if conversation and conversation.user_id != user.id:
        raise HTTPException(404, "Conversation not found")
    if not conversation:
        conversation = Conversation(user_id=user.id, title=f"{crop} image diagnosis")
        db.add(conversation); db.commit(); db.refresh(conversation)
    ext = {"image/jpeg":".jpg","image/png":".png","image/webp":".webp"}[image.content_type]
    image_name = f"{uuid.uuid4().hex}{ext}"
    # Do not persist raw images by default; only store a random reference in message metadata.
    try:
        result, sources = diagnose_image(content, image.content_type, crop, district, symptoms, language)
    except Exception as exc:
        raise HTTPException(502, str(exc))
    save_message(db, conversation, "user", f"Image submitted for {crop}. Symptoms: {symptoms}", image_name)
    save_message(db, conversation, "assistant", result)
    return {"conversation_id":conversation.id,"analysis":result,"sources":sources}

@app.get("/api/history")
def history(db: Session = Depends(get_db), user: User = Depends(current_user)):
    items = db.query(Conversation).filter_by(user_id=user.id).order_by(desc(Conversation.created_at)).limit(50).all()
    return [{"id":c.id,"title":c.title,"created_at":c.created_at.isoformat()} for c in items]

@app.get("/api/history/{conversation_id}")
def history_detail(conversation_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    c = db.get(Conversation, conversation_id)
    if not c or c.user_id != user.id: raise HTTPException(404, "Conversation not found")
    return {"id":c.id,"title":c.title,"messages":[{"role":m.role,"content":m.content,"created_at":m.created_at.isoformat()} for m in c.messages]}

@app.delete("/api/history/{conversation_id}")
def delete_history(conversation_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    c = db.get(Conversation, conversation_id)
    if not c or c.user_id != user.id: raise HTTPException(404, "Conversation not found")
    db.delete(c); db.commit()
    return {"status":"deleted"}

@app.get("/api/guidelines")
def guidelines_info():
    folder = ROOT / "backend" / "data" / "guidelines"
    names = [p.name for p in folder.iterdir() if p.is_file()]
    return {"documents":names,"message":"Add official PDF, TXT or MD guideline files to backend/data/guidelines and redeploy."}

# Serve built React app from the same Render web service.
frontend_dist = ROOT / "frontend" / "dist"
if frontend_dist.exists():
    app.mount("/assets", StaticFiles(directory=frontend_dist / "assets"), name="assets")
    @app.get("/{full_path:path}")
    def frontend(full_path: str):
        candidate = frontend_dist / full_path
        if candidate.is_file() and frontend_dist in candidate.parents:
            return FileResponse(candidate)
        return FileResponse(frontend_dist / "index.html")
