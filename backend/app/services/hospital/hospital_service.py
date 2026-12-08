from database.hospital.hospital_repository import (
    insert_hospital, get_hospitals_by_status, update_hospital_status
)
from backend.app.schemas.hospital.hospital import HospitalCreate, HospitalResponse

def register_hospital(data: HospitalCreate) -> int:
    record = data.model_dump()
    return insert_hospital(record)

def get_pending_hospitals() -> list[HospitalResponse]:
    records = get_hospitals_by_status("PENDING")
    return [HospitalResponse.model_validate(r) for r in records]

def get_approved_hospitals() -> list[HospitalResponse]:
    records = get_hospitals_by_status("APPROVED")
    return [HospitalResponse.model_validate(r) for r in records]

def approve_hospital(hospital_id: int) -> bool:
    return update_hospital_status(hospital_id, "APPROVED")

def reject_hospital(hospital_id: int, reason: str) -> bool:
    return update_hospital_status(hospital_id, "REJECTED", reason)