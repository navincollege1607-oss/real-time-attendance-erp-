from datetime import datetime, timedelta

from attendance.attendance_manager import (
    AttendanceManager
)


manager = AttendanceManager()

print("======================================")
print(" ATTENDANCE 5-MINUTE WINDOW TEST")
print("======================================")


# -----------------------------------------
# TEST 1
# Lecture started 2 minutes ago
# -----------------------------------------

lecture_start = datetime.now() - timedelta(
    minutes=2
)

print()
print("Test 1:")
print("Lecture started 2 minutes ago.")

result = manager.mark_present(
    "STU001",
    "Window Test 1",
    lecture_start
)

print(result)


# -----------------------------------------
# TEST 2
# Lecture started 10 minutes ago
# -----------------------------------------

lecture_start = datetime.now() - timedelta(
    minutes=10
)

print()
print("Test 2:")
print("Lecture started 10 minutes ago.")

result = manager.mark_present(
    "STU001",
    "Window Test 2",
    lecture_start
)

print(result)


# -----------------------------------------
# TEST 3
# Duplicate test
# -----------------------------------------

lecture_start = datetime.now() - timedelta(
    minutes=2
)

print()
print("Test 3:")
print("Trying the same student again.")

result = manager.mark_present(
    "STU001",
    "Window Test 1",
    lecture_start
)

print(result)


print()
print("======================================")
print(" TEST COMPLETE")
print("======================================")