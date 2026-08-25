from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.courses.models import Choice, Course, Lesson, Question, Quiz, Section
from apps.enrollments import services
from apps.enrollments.models import Enrollment

User = get_user_model()


class Command(BaseCommand):
    help = "Creates demo users, a sample course, and one partially-progressed enrollment."

    @transaction.atomic
    def handle(self, *args, **options):
        admin, created = User.objects.get_or_create(
            username="admin",
            defaults={"email": "admin@example.com", "role": User.Role.ADMIN, "is_staff": True, "is_superuser": True},
        )
        if created:
            admin.set_password("admin12345")
            admin.save()
            self.stdout.write(self.style.SUCCESS("Created admin: admin / admin12345"))

        instructor, created = User.objects.get_or_create(
            username="instructor",
            defaults={
                "email": "instructor@example.com",
                "first_name": "Rae",
                "last_name": "Okafor",
                "role": User.Role.INSTRUCTOR,
            },
        )
        if created:
            instructor.set_password("instructor12345")
            instructor.save()
            self.stdout.write(self.style.SUCCESS("Created instructor: instructor / instructor12345"))

        student, created = User.objects.get_or_create(
            username="student",
            defaults={
                "email": "student@example.com",
                "first_name": "Jordan",
                "last_name": "Alvarez",
                "role": User.Role.STUDENT,
            },
        )
        if created:
            student.set_password("student12345")
            student.save()
            self.stdout.write(self.style.SUCCESS("Created student: student / student12345"))

        course, created = Course.objects.get_or_create(
            title="Workplace Data Literacy",
            defaults={
                "description": (
                    "A practical introduction to reading the reports your team already "
                    "generates — funnels, cohorts, and the questions worth asking before "
                    "trusting a number."
                ),
                "instructor": instructor,
                "status": Course.Status.PUBLISHED,
            },
        )
        if not created:
            self.stdout.write("Course already exists, skipping content seed.")
            return

        s1 = Section.objects.create(course=course, title="Getting Started", order=1)
        welcome = Lesson.objects.create(
            section=s1,
            title="Welcome to the Course",
            content_type=Lesson.ContentType.TEXT,
            order=1,
            text_content=(
                "Welcome! Over the next few lessons you'll learn how to read a funnel "
                "report, recognize when a drop-off is worth investigating, and check "
                "your understanding with a short quiz."
            ),
        )
        Lesson.objects.create(
            section=s1,
            title="Reading a Funnel Report",
            content_type=Lesson.ContentType.VIDEO,
            order=2,
            duration_seconds=600,
        )

        s2 = Section.objects.create(course=course, title="Check Your Understanding", order=2)
        quiz_lesson = Lesson.objects.create(
            section=s2, title="Funnel Basics Quiz", content_type=Lesson.ContentType.QUIZ, order=1
        )
        quiz = Quiz.objects.create(lesson=quiz_lesson, passing_score_pct=70)

        q1 = Question.objects.create(quiz=quiz, text="What does a funnel report primarily show?", order=1)
        Choice.objects.create(question=q1, text="Server uptime over time", is_correct=False)
        Choice.objects.create(
            question=q1, text="Where users drop off across a multi-step process", is_correct=True
        )
        Choice.objects.create(question=q1, text="Database schema", is_correct=False)

        q2 = Question.objects.create(
            quiz=quiz, text="A high drop-off rate between two steps usually means:", order=2
        )
        Choice.objects.create(question=q2, text="The step is working well", is_correct=False)
        Choice.objects.create(
            question=q2, text="It's worth investigating as a possible friction point", is_correct=True
        )
        Choice.objects.create(question=q2, text="Nothing — it's expected", is_correct=False)

        Lesson.objects.create(
            section=s2, title="Reference Guide", content_type=Lesson.ContentType.DOCUMENT, order=2
        )

        enrollment, _ = Enrollment.objects.get_or_create(user=student, course=course)
        services.mark_document_read(enrollment, welcome)

        self.stdout.write(self.style.SUCCESS(f"Seeded course '{course.title}' with demo content and one enrollment."))
        self.stdout.write(
            "Video and document lessons have no file attached — upload one via /admin/ "
            "on the Lesson record to see playback and heartbeat tracking in action."
        )
