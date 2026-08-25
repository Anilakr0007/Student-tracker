from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    class Role(models.TextChoices):
        STUDENT = "student", "Student"
        INSTRUCTOR = "instructor", "Instructor"
        ADMIN = "admin", "Admin"

    role = models.CharField(max_length=20, choices=Role.choices, default=Role.STUDENT)
    email = models.EmailField(blank=True)

    @property
    def is_student(self):
        return self.role == self.Role.STUDENT

    @property
    def is_instructor(self):
        return self.role == self.Role.INSTRUCTOR

    @property
    def is_admin_role(self):
        return self.role == self.Role.ADMIN

    @property
    def can_manage_courses(self):
        return self.role in (self.Role.INSTRUCTOR, self.Role.ADMIN) or self.is_staff

    def __str__(self):
        return self.get_full_name() or self.username
