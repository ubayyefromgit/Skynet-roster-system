from typing import List, Dict, Any
from app.db.models import Assignment, Student
from app.core.weather_minima import get_minima, evaluate_weather_against_minima

def calculate_constraint_violations(assignments: List[Assignment]) -> Dict[str, int]:
    """
    Checks for hard constraint violations in the final set of assignments.
    """
    student_slots = {}
    instructor_slots = {}
    asset_slots = {}
    
    violations = {
        "student_conflicts": 0,
        "instructor_conflicts": 0,
        "asset_conflicts": 0,
        "total_violations": 0
    }

    for a in assignments:
        # 1. Student Double Booking
        s_key = (a.student_id, a.start_time)
        if s_key in student_slots:
            violations["student_conflicts"] += 1
        student_slots[s_key] = a.id

        # 2. Instructor Double Booking
        i_key = (a.instructor_id, a.start_time)
        if i_key in instructor_slots:
            violations["instructor_conflicts"] += 1
        instructor_slots[i_key] = a.id

        # 3. Asset Double Booking
        aset_key = (a.asset_id, a.start_time)
        if aset_key in asset_slots:
            violations["asset_conflicts"] += 1
        asset_slots[aset_key] = a.id

    violations["total_violations"] = (
        violations["student_conflicts"] + 
        violations["instructor_conflicts"] + 
        violations["asset_conflicts"]
    )
    return violations

def calculate_dispatch_accuracy(assignments: List[Assignment], weather_lookup: Dict[Any, Dict]) -> Dict[str, Any]:
    """
    Verifies if the dispatch decisions (GO, NO_GO, SIM, NEEDS_REVIEW) match the deterministic rules.
    weather_lookup: dict mapping (slot_start) or similar to weather data. 
    Simplified: expects weather info attached or available.
    """
    stats = {
        "correct_go": 0,
        "correct_no_go": 0,
        "correct_sim": 0,
        "incorrect_decisions": 0,
        "total_checked": 0,
        "accuracy_rate": 1.0
    }

    for a in assignments:
        # Skip if no decision made (e.g. just scheduled) - or should we penalize?
        # Assuming dispatch has run.
        if not a.weather_decision:
            continue
            
        stats["total_checked"] += 1
        
        # Re-evaluate ground truth
        # Find weather for this assignment
        # For eval, we might pass a direct lookup map keyed by time/location
        # Simplified: key by start_time
        w_data = weather_lookup.get(a.start_time)
        
        if not w_data:
            # If no weather data, should be NEEDS_REVIEW
            if a.weather_decision == "NEEDS_REVIEW":
                stats["correct_no_go"] += 1 # Or correct_needs_review? Grouping into buckets.
            else:
                stats["incorrect_decisions"] += 1
            continue

        minima = get_minima(a.student.phase, a.sortie_type)
        expected_decision = evaluate_weather_against_minima(w_data, minima)
        
        # Check SIM logic logic:
        # If expected is NO_GO, but actual is SIM, Check if Sim was valid substitution.
        # This requires checking if asset is SIM.
        
        actual = a.weather_decision
        
        if actual == "SIM":
            if a.asset.type == "SIMULATOR":
                # Valid Sim Sub?
                # If ground truth says GO, then SIM is inefficient but valid? Or incorrect?
                # If ground truth weather says NO_GO, then SIM is a valid save.
                if expected_decision == "NO_GO":
                     stats["correct_sim"] += 1
                else:
                     # Weather was good, but we used Sim? Maybe inefficient, or maybe scheduled as Sim originally.
                     # If originally Sim, expected is GO.
                     stats["correct_go"] += 1 
            else:
                # Marked SIM but asset not SIM?
                stats["incorrect_decisions"] += 1
        elif actual == expected_decision:
            if actual == "GO": stats["correct_go"] += 1
            elif actual == "NO_GO": stats["correct_no_go"] += 1
        else:
            stats["incorrect_decisions"] += 1

    if stats["total_checked"] > 0:
        stats["accuracy_rate"] = 1.0 - (stats["incorrect_decisions"] / stats["total_checked"])
    
    return stats

def calculate_churn_rate(old_assignments: List[Assignment], new_assignments: List[Assignment]) -> float:
    """
    Calculates churn: Percentage of assignments changed (time, asset, instructor) between versions.
    Assumes comparison of same timeframe.
    """
    if not old_assignments:
        return 0.0
        
    # Build map of old: student_id -> assignment details
    old_map = {a.student_id: a for a in old_assignments}
    
    changed = 0
    total = len(new_assignments)
    
    for new_a in new_assignments:
        old_a = old_map.get(new_a.student_id)
        if not old_a:
            changed += 1 # New assignment
        else:
            # Check for changes
            if (new_a.start_time != old_a.start_time or 
                new_a.instructor_id != old_a.instructor_id or
                new_a.asset_id != old_a.asset_id):
                changed += 1
                
    # Also removed assignments count as churn?
    # prompt: "churn_rate = changed_assignments / total_assignments"
    
    return float(changed) / total if total > 0 else 0.0

def calculate_coverage_rate(assignments: List[Assignment], students: List[Student]) -> float:
    """
    Ratio of scheduled sorties vs required.
    Simplified: Assumes 1 sortie per student per period for this metric.
    """
    scheduled_students = set(a.student_id for a in assignments)
    total_students = len(students)
    
    if total_students == 0: return 1.0
    
    return len(scheduled_students) / total_students
