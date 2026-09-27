from attendance.attendance_manager import AttendanceManager


manager = AttendanceManager()

print("================================")
print(" ATTENDANCE MANAGER TEST")
print("================================")


result = manager.mark_present(
    "STU001",
    "Test Lecture"
)

print()
print("Result:")
print(result)


print()
print("Today's Attendance:")
print("--------------------------------")

records = manager.get_today_attendance()

for record in records:
    print(record)