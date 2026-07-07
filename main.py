from fastapi import FastAPI, HTTPException, status, Depends, Request
from fastapi.responses import JSONResponse
from typing import Optional, Any
from pydantic import BaseModel, Field
from sqlalchemy import create_engine, Column, Integer, String, Float
from sqlalchemy.orm import sessionmaker, declarative_base, Session
from datetime import datetime

DATABASE_URL = "mysql+pymysql://root:password@localhost:3306/ecommerce_db"

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
base = declarative_base()

class SmartHomePlanModel(base):
    __tablename__ = "smart_home_plans"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    plan_code = Column(String(50), nullable=False, unique=True)
    plan_name = Column(String(255), nullable=False)
    device_quantity = Column(Integer, nullable=False)
    price = Column(Float, nullable=False) 

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


class SmartHomePlanSchema(BaseModel):
    plan_code: str = Field(..., min_length=1)
    plan_name: str = Field(..., min_length=1)
    device_quantity: int = Field(..., gt=0) 
    price: float = Field(..., gt=0.0)       


class ApiResponse:
    @staticmethod
    def _to_dict(data: Any) -> Any:
        if isinstance(data, list):
            return [ApiResponse._to_dict(item) for item in data]
        if hasattr(data, "__table__"):  
            return {c.name: getattr(data, c.name) for c in data.__table__.columns}
        return data

    @staticmethod
    def success(message: str = "Thành công", data: Any = None, status_code: int = 200, path: str = "") -> JSONResponse:
        return JSONResponse(
            status_code=status_code,
            content={
                "statusCode": status_code,
                "message": message,
                "error": None,
                "data": ApiResponse._to_dict(data),
                "path": path,
                "timestamp": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
            }
        )

    @staticmethod
    def error(message: str, error_type: str = "Bad Request", status_code: int = 400, path: str = "") -> HTTPException:
        return HTTPException(
            status_code=status_code,
            detail={
                "statusCode": status_code,
                "message": message,
                "error": error_type,
                "data": None,
                "path": path,
                "timestamp": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
            }
        )

app = FastAPI(title="Smart Home Plans Management API")

@app.exception_handler(HTTPException)
async def custom_http_exception_handler(request: Request, exc: HTTPException):
    if isinstance(exc.detail, dict):
        return JSONResponse(status_code=exc.status_code, content=exc.detail)
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "statusCode": exc.status_code,
            "message": str(exc.detail),
            "error": "HTTP Exception",
            "data": None,
            "path": str(request.url.path),
            "timestamp": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
        }
    )

@app.post("/smart-home-plans", status_code=status.HTTP_201_CREATED)
def create_smart_home_plan(payload: SmartHomePlanSchema, request: Request, db: Session = Depends(get_db)):
    current_path = str(request.url.path)
    
    existing_plan = db.query(SmartHomePlanModel).filter(
        SmartHomePlanModel.plan_code == payload.plan_code
    ).first()

    if existing_plan:
        raise ApiResponse.error("Plan code already exists", "Bad Request", 400, current_path)

    try:
        new_plan = SmartHomePlanModel(
            plan_code=payload.plan_code,
            plan_name=payload.plan_name,
            device_quantity=payload.device_quantity,
            price=payload.price
        )

        db.add(new_plan)
        db.commit()
        db.refresh(new_plan)

        return ApiResponse.success("Thêm gói thiết bị thành công", new_plan, 201, current_path)
    
    except Exception as e:
        db.rollback() 
        raise ApiResponse.error(f"Lỗi hệ thống cơ sở dữ liệu: {str(e)}", "Internal Server Error", 500, current_path)

@app.get("/smart-home-plans", status_code=status.HTTP_200_OK)
def get_all_plans(request: Request, db: Session = Depends(get_db)):
    current_path = str(request.url.path)
    plans = db.query(SmartHomePlanModel).all()

    return ApiResponse.success("Lấy danh sách thành công", plans, 200, current_path)

@app.get("/smart-home-plans/{plan_id}", status_code=status.HTTP_200_OK)
def get_plan_detail(plan_id: int, request: Request, db: Session = Depends(get_db)):
    current_path = str(request.url.path)
    plan = db.query(SmartHomePlanModel).filter(SmartHomePlanModel.id == plan_id).first()

    if not plan:
        raise ApiResponse.error("Plan not found", "Not Found", 404, current_path)
    
    return ApiResponse.success("Lấy thông tin chi tiết thành công", plan, 200, current_path)