from fastapi import FastAPI, status, Request, HTTPException, Response
from pydantic import BaseModel, Field
from typing import Optional, Any, Literal
from fastapi.responses import JSONResponse
from datetime import datetime, date
from fastapi.exceptions import RequestValidationError

app = FastAPI()

desks = [
    {"id": 1, "desk_number": "DSK-A-01", "zone": "Zone A - Quiet Space", "price_per_day": 150000.0, "status": "AVAILABLE"},
    {"id": 2, "desk_number": "DSK-B-02", "zone": "Zone B - Creative", "price_per_day": 200000.0, "status": "AVAILABLE"},
    {"id": 3, "desk_number": "DSK-C-03", "zone": "Zone C - Panoramic", "price_per_day": 250000.0, "status": "MAINTENANCE"}
]

bookings = [
    {
        "id": 1,
        "desk_id": 1,
        "customer_name": "Nguyen Van A",
        "booking_date": "2026-07-01",
        "payment_status": "PAID"
    }
]

class BaseResponse(BaseModel):
    status_code: int
    message: str
    data: Optional[Any] | None
    error: Optional[str] | None
    timestamp: str
    path: str

class CreateDesk(BaseModel):
    desk_number: str
    zone: str = Field(min_length=2, max_length=255)
    price_per_day: float = Field(gt=0)
    status: Literal["AVAILABLE", "UNAVAILABLE", "MAINTENANCE"]

class UpdateDesk(BaseModel):
    desk_number: str
    zone: str = Field(min_length=2, max_length=255)
    price_per_day: float = Field(gt=0)
    status: Literal["AVAILABLE", "UNAVAILABLE", "MAINTENANCE"]

class CreateBooking(BaseModel):
    desk_id: int
    customer_name: str = Field(min_length=2, max_length=255)
    booking_date: date
    payment_status: Literal["PENDING", "PAID", "CANCELLED"]

def create_response(request: Request,
                    status_code: int,
                    message: str,
                    data: Any | None = None,
                    error: str | None = None):
    return BaseResponse(
        status_code= status_code,
        message = message,
        data = data,
        error = error,
        timestamp = datetime.now().isoformat(),
        path = request.url.path
    )

@app.exception_handler(HTTPException)
def http_exception_handler(request: Request, exc: HTTPException):
    response = create_response(request = request, status_code= exc.status_code, message = "Request Failed", error= exc.detail)
    return JSONResponse(status_code=exc.status_code, content=response.model_dump())

@app.exception_handler(RequestValidationError)
def validation_exception_handler(request, exc):
    response = create_response(request = request, status_code= 422, message = "Validation Error", error= exc.errors())
    return JSONResponse(status_code=422, content=response.model_dump())

@app.post("/desks", response_model=BaseResponse, status_code= status.HTTP_201_CREATED)
def create_desk(data: CreateDesk, request: Request):
    desk = next((desk for desk in desks if desk["desk_number"] == data.desk_number), None)
    if desk:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Desk number already exists"
        )
    new_desk = {
        "id": max((desk["id"] for desk in desks), default=0) + 1,
        "desk_number": data.desk_number,
        "zone": data.zone,
        "price_per_day": data.price_per_day,
        "status": data.status
    }
    desks.append(new_desk)
    return create_response(request, status.HTTP_201_CREATED, "Thêm thành công bàn làm việc mới", new_desk)

@app.get("/desks", response_model=BaseResponse, status_code= status.HTTP_200_OK)
def get_desks(request: Request,
              zone_keyword: str | None = None,
              max_price: float | None = None,
              status_input: Literal["AVAILABLE", "UNAVAILABLE", "MAINTENANCE"] | None = None):
    result = desks
    if zone_keyword:
        result = [desk for desk in result if zone_keyword.lower().strip() in desk["zone"].strip().lower()]
    if max_price is not None:
        result = [desk for desk in result if desk["price_per_day"] <= max_price]
    if status_input:
        result = [desk for desk in result if desk["status"] == status_input]
    return create_response(request, status.HTTP_200_OK, "Danh sách bàn làm việc", result)

@app.get("/desks/{desk_id}", response_model=BaseResponse, status_code= status.HTTP_200_OK)
def get_desk_by_id(request: Request, desk_id: int):
    desk = next((desk for desk in desks if desk["id"] == desk_id), None)
    if desk is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Desk not found"
        )
    return create_response(request, status.HTTP_200_OK, "Lấy thành công thông tin bàn làm việc", desk)

@app.put("/desks/{desk_id}", response_model=BaseResponse, status_code= status.HTTP_200_OK)
def update_desk(request: Request, desk_id: int, data: UpdateDesk):
    desk = next((desk for desk in desks if desk["id"] == desk_id), None)
    if desk is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Desk not found"
        )
    duplicate = next((desk for desk in desks if desk["desk_number"] == data.desk_number and desk["id"] != desk_id), None)
    if duplicate:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Desk number already exists"
        )
    desk["desk_number"] = data.desk_number
    desk["zone"] = data.zone
    desk["price_per_day"] = data.price_per_day
    desk["status"] = data.status
    return create_response(request, status.HTTP_200_OK, "Đã cập nhật thành công", desk)

@app.delete("/desks/{desk_id}", status_code= status.HTTP_204_NO_CONTENT)
def delete_desk(desk_id: int):
    for i, desk in enumerate(desks):
        if desk["id"] == desk_id:
            desks.pop(i)
            return Response(status_code=status.HTTP_204_NO_CONTENT)
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Desk not found"
    )

@app.post("/bookings", response_model=BaseResponse, status_code= status.HTTP_201_CREATED)
def create_booking(request: Request, data: CreateBooking):
    desk = next((desk for desk in desks if desk["id"] == data.desk_id), None)
    if desk is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Desk not found"
        )
    if desk["status"] != "AVAILABLE":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Desk is not Available"
        )
    is_overbooked = any(
        booking["desk_id"] == data.desk_id and str(booking["booking_date"]) == str(data.booking_date)
        for booking in bookings
    )
    if is_overbooked:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Vị trí này đã có người đặt trong ngày"
        )
    new_booking = {
        "id": max((booking["id"] for booking in bookings), default=0) + 1,
        "desk_id": data.desk_id,
        "customer_name": data.customer_name,
        "booking_date": data.booking_date,
        "payment_status": data.payment_status
    }
    bookings.append(new_booking)
    return create_response(request, status.HTTP_201_CREATED, "Đặt chỗ bàn làm việc thành công", new_booking)

@app.get("/bookings", response_model=BaseResponse, status_code= status.HTTP_200_OK)
def get_bookings(request: Request):
    return create_response(request, status.HTTP_200_OK, "Danh sách lịch sử đặt chỗ", bookings)