from __future__ import annotations

import uuid

from fastapi import APIRouter

from ascend_api.core.context import Admin, Staff, Student

from . import schemas, service

router = APIRouter()
Id = uuid.UUID


@router.get("/my/studies", operation_id="getMyStudies")
def get_my_studies(ctx: Student) -> schemas.MyStudies:
    return service.my_studies(ctx)


@router.get("/studio/departments", operation_id="listDepartments")
def list_departments(ctx: Staff) -> schemas.Departments:
    return service.departments(ctx)


@router.post("/studio/departments", operation_id="createDepartment", status_code=201)
def create_department(body: schemas.DepartmentSave, ctx: Admin) -> schemas.Departments:
    return service.save_department(ctx, body)


@router.put("/studio/departments/{department_id}", operation_id="updateDepartment")
def update_department(department_id: Id, body: schemas.DepartmentSave, ctx: Admin) -> schemas.Departments:
    return service.save_department(ctx, body, department_id)


@router.delete("/studio/departments/{department_id}", operation_id="deleteDepartment", status_code=204)
def delete_department(department_id: Id, ctx: Admin) -> None:
    service.delete_department(ctx, department_id)


@router.get("/studio/classes", operation_id="listClasses")
def list_classes(ctx: Staff) -> schemas.Classes:
    return schemas.Classes(items=service.classes(ctx))


@router.post("/studio/classes", operation_id="createClass", status_code=201)
def create_class(body: schemas.ClassSave, ctx: Admin) -> schemas.ClassView:
    return service.save_class(ctx, body)


@router.get("/studio/classes/{class_id}", operation_id="getClass")
def get_class(class_id: Id, ctx: Staff) -> schemas.ClassDetail:
    return service.class_detail(ctx, class_id)


@router.put("/studio/classes/{class_id}", operation_id="updateClass")
def update_class(class_id: Id, body: schemas.ClassSave, ctx: Admin) -> schemas.ClassView:
    return service.save_class(ctx, body, class_id)


@router.delete("/studio/classes/{class_id}", operation_id="deleteClass", status_code=204)
def delete_class(class_id: Id, ctx: Admin) -> None:
    service.delete_class(ctx, class_id)


@router.put("/studio/classes/{class_id}/members", operation_id="setClassMembers")
def set_class_members(class_id: Id, body: schemas.ClassMembers, ctx: Admin) -> schemas.ClassDetail:
    return service.set_members(ctx, class_id, body)


@router.get("/studio/schedule", operation_id="getSchedule")
def get_schedule(ctx: Staff) -> schemas.Schedule:
    return schemas.Schedule(items=service.schedule(ctx))


@router.post("/studio/schedule", operation_id="createScheduleSlot", status_code=201)
def create_schedule_slot(body: schemas.ScheduleSlotSave, ctx: Admin) -> schemas.Schedule:
    return service.save_slot(ctx, body)


@router.put("/studio/schedule/{slot_id}", operation_id="updateScheduleSlot")
def update_schedule_slot(slot_id: Id, body: schemas.ScheduleSlotSave, ctx: Admin) -> schemas.Schedule:
    return service.save_slot(ctx, body, slot_id)


@router.delete("/studio/schedule/{slot_id}", operation_id="deleteScheduleSlot", status_code=204)
def delete_schedule_slot(slot_id: Id, ctx: Admin) -> None:
    service.delete_slot(ctx, slot_id)


@router.get("/studio/assignments", operation_id="listAssignments")
def list_assignments(ctx: Staff, class_id: Id | None = None) -> schemas.Assignments:
    return service.assignments(ctx, class_id)


@router.post("/studio/assignments", operation_id="createAssignment", status_code=201)
def create_assignment(body: schemas.AssignmentSave, ctx: Staff) -> schemas.AssignmentDetail:
    return service.save_assignment(ctx, body)


@router.get("/studio/assignments/{assignment_id}", operation_id="getAssignment")
def get_assignment(assignment_id: Id, ctx: Staff) -> schemas.AssignmentDetail:
    return service.assignment_detail(ctx, assignment_id)


@router.put("/studio/assignments/{assignment_id}", operation_id="updateAssignment")
def update_assignment(assignment_id: Id, body: schemas.AssignmentSave, ctx: Staff) -> schemas.AssignmentDetail:
    return service.save_assignment(ctx, body, assignment_id)


@router.post("/studio/assignments/{assignment_id}/status", operation_id="setAssignmentStatus")
def set_assignment_status(assignment_id: Id, body: schemas.AssignmentStatus, ctx: Staff) -> schemas.AssignmentDetail:
    return service.set_assignment_status(ctx, assignment_id, body.status)


@router.delete("/studio/assignments/{assignment_id}", operation_id="deleteAssignment", status_code=204)
def delete_assignment(assignment_id: Id, ctx: Staff) -> None:
    service.delete_assignment(ctx, assignment_id)


@router.get("/studio/learners/{learner_id}", operation_id="getLearnerReport")
def get_learner_report(learner_id: Id, ctx: Staff) -> schemas.LearnerReport:
    return service.learner_report(ctx, learner_id)


@router.get("/studio/report", operation_id="getInstitutionReport")
def get_institution_report(ctx: Admin) -> schemas.InstitutionReport:
    return service.institution_report(ctx)
