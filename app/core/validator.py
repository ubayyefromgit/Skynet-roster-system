from typing import List
from app.db.models import Assignment

class ConstraintViolationError(Exception):
    """Raised when a hard constraint is violated in the generated roster."""
    pass

def validate_roster_constraints(assignments: List[Assignment]):
    """
    Validates the generated assignments against hard constraints.
    Raises ConstraintViolationError if any constraint is violated.
    
    Checks:
    1. No student double booking.
    2. No instructor double booking.
    3. No asset double booking.
    """
    student_slots = {}
    instructor_slots = {}
    asset_slots = {}

    for assignment in assignments:
        # Check Student Double Booking
        if assignment.student_id:
            key = (assignment.student_id, assignment.start_time)
            if key in student_slots:
                raise ConstraintViolationError(f"Double booking detected for Student {assignment.student_id} at {assignment.start_time}")
            student_slots[key] = assignment.id

        # Check Instructor Double Booking
        if assignment.instructor_id:
            key = (assignment.instructor_id, assignment.start_time)
            if key in instructor_slots:
                raise ConstraintViolationError(f"Double booking detected for Instructor {assignment.instructor_id} at {assignment.start_time}")
            instructor_slots[key] = assignment.id

        # Check Asset Double Booking
        if assignment.asset_id:
            key = (assignment.asset_id, assignment.start_time)
            if key in asset_slots:
                raise ConstraintViolationError(f"Double booking detected for Asset {assignment.asset_id} at {assignment.start_time}")
            asset_slots[key] = assignment.id

    # Additional validations can be added here (e.g. check against availability records if loaded)
    return True
