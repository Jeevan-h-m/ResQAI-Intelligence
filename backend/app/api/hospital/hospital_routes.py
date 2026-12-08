from fastapi import APIRouter, HTTPException, Header, Depends
from backend.app.schemas.hospital.hospital import HospitalCreate, HospitalResponse
from backend.app.services.hospital.hospital_service import (
    register_hospital, get_pending_hospitals, get_approved_hospitals,
    approve_hospital, reject_hospital
)

router = APIRouter(prefix="/api/v1/hospitals", tags=["Hospitals"])

# Simple admin key protection for the prototype
ADMIN_KEY = "resqai-admin-2026"

def verify_admin(x_admin_key: str = Header(None)):
    if x_admin_key != ADMIN_KEY:
        raise HTTPException(status_code=401, detail="Unauthorized. Invalid Admin Key.")

@router.post("/register", status_code=201)
def register(data: HospitalCreate):
    hospital_id = register_hospital(data)
    return {"message": "Hospital registered successfully. Pending approval.", "hospital_id": hospital_id}

@router.get("/approved", response_model=list[HospitalResponse])
def get_approved():
    return get_approved_hospitals()

@router.get("/pending", response_model=list[HospitalResponse], dependencies=[Depends(verify_admin)])
def get_pending():
    return get_pending_hospitals()

@router.patch("/{hospital_id}/approve", dependencies=[Depends(verify_admin)])
def approve(hospital_id: int):
    if approve_hospital(hospital_id):
        return {"message": "Hospital approved successfully."}
    raise HTTPException(status_code=404, detail="Hospital not found.")

@router.patch("/{hospital_id}/reject", dependencies=[Depends(verify_admin)])
def reject(hospital_id: int, reason: str = "Information incomplete"):
    if reject_hospital(hospital_id, reason):
        return {"message": "Hospital rejected."}
    raise HTTPException(status_code=404, detail="Hospital not found.")