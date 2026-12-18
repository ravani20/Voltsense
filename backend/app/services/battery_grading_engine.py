def calculate_battery_grade(state_of_health: float):

    if not 0 <= state_of_health <= 100:
        raise ValueError("State of health must be between 0 and 100.")

    if state_of_health >= 90:
        grade = "A"
        condition = "Excellent"
        description = "Battery is in excellent health."

    elif state_of_health >= 80:
        grade = "B"
        condition = "Good"
        description = "Battery is in good health."

    elif state_of_health >= 70:
        grade = "C"
        condition = "Fair"
        description = "Battery health has declined. Monitor its performance."

    else:
        grade = "D"
        condition = "Poor"
        description = "Battery health is poor. Inspection is recommended."

    return {
        "grade": grade,
        "condition": condition,
        "description": description,
        "state_of_health": round(state_of_health, 2),
        "grading_method": "SOH_threshold_based",
        "is_ml_prediction": False
    }
