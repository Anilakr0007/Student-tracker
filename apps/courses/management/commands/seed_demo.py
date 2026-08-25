from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.courses.models import Choice, Course, Lesson, Question, Quiz, Section
from apps.enrollments import services
from apps.enrollments.models import Enrollment
from apps.organizations.models import Organization

User = get_user_model()


class Command(BaseCommand):
    help = "Creates a platform admin, two demo organizations (to show tenant isolation), and one seeded course each."

    @transaction.atomic
    def handle(self, *args, **options):
        admin = self._get_or_create_user(
            "admin", email="admin@example.com", role=User.Role.ADMIN, password="admin12345",
            is_staff=True, is_superuser=True,
        )

        instructors_group = self._instructors_group()

        self._seed_org(
            org_name="Acme Corp",
            org_slug="acme-corp",
            instructor_username="instructor",
            instructor_name=("Rae", "Okafor"),
            student_username="student",
            student_name=("Jordan", "Alvarez"),
            course_title="Workplace Data Literacy",
            course_description=(
                "A practical introduction to reading the reports your team already "
                "generates — funnels, cohorts, and the questions worth asking before "
                "trusting a number."
            ),
            instructors_group=instructors_group,
        )

        self._seed_org(
            org_name="Globex Institute",
            org_slug="globex-institute",
            instructor_username="instructor2",
            instructor_name=("Sam", "Nguyen"),
            student_username="student2",
            student_name=("Priya", "Desai"),
            course_title="Intro to Research Ethics",
            course_description=(
                "The core principles behind responsible research — consent, "
                "disclosure, and how to recognize a conflict of interest before it "
                "becomes one."
            ),
            instructors_group=instructors_group,
        )

        self.stdout.write(self.style.SUCCESS("\nDemo data ready. Two separate organizations were seeded so you can"))
        self.stdout.write(self.style.SUCCESS("confirm tenant isolation: log in as 'student' vs 'student2' and note"))
        self.stdout.write(self.style.SUCCESS("neither can see the other org's course, roster, or dashboard."))

    def _get_or_create_user(self, username, **fields):
        password = fields.pop("password")
        user, created = User.objects.get_or_create(username=username, defaults=fields)
        if created:
            user.set_password(password)
            user.save()
            self.stdout.write(self.style.SUCCESS(f"Created user: {username} / {password}"))
        return user

    def _instructors_group(self):
        group, _ = Group.objects.get_or_create(name="Instructors")
        group.permissions.set(Permission.objects.filter(content_type__app_label="courses"))
        return group

    def _seed_org(
        self,
        *,
        org_name,
        org_slug,
        instructor_username,
        instructor_name,
        student_username,
        student_name,
        course_title,
        course_description,
        instructors_group,
    ):
        organization, _ = Organization.objects.get_or_create(name=org_name, defaults={"slug": org_slug})

        instructor = self._get_or_create_user(
            instructor_username,
            email=f"{instructor_username}@example.com",
            first_name=instructor_name[0],
            last_name=instructor_name[1],
            role=User.Role.INSTRUCTOR,
            organization=organization,
            is_staff=True,  # so they can actually reach /admin/ to author content
            password=f"{instructor_username}12345",
        )
        instructor.groups.add(instructors_group)

        student = self._get_or_create_user(
            student_username,
            email=f"{student_username}@example.com",
            first_name=student_name[0],
            last_name=student_name[1],
            role=User.Role.STUDENT,
            organization=organization,
            password=f"{student_username}12345",
        )

        course, created = Course.objects.get_or_create(
            title=course_title,
            organization=organization,
            defaults={
                "description": course_description,
                "instructor": instructor,
                "status": Course.Status.PUBLISHED,
            },
        )
        if not created:
            self.stdout.write(f"Course '{course_title}' already exists for {org_name}, skipping content seed.")
            return

        s1 = Section.objects.create(course=course, title="Getting Started", order=1)
        welcome = Lesson.objects.create(
            section=s1,
            title="Welcome to the Course",
            content_type=Lesson.ContentType.TEXT,
            order=1,
            text_content=f"Welcome to {course_title}! Work through each lesson, then check your understanding with the quiz.",
        )
        Lesson.objects.create(
            section=s1, title="Core Concepts", content_type=Lesson.ContentType.VIDEO, order=2, duration_seconds=600
        )

        s2 = Section.objects.create(course=course, title="Check Your Understanding", order=2)
        quiz_lesson = Lesson.objects.create(
            section=s2, title="Quick Quiz", content_type=Lesson.ContentType.QUIZ, order=1
        )
        quiz = Quiz.objects.create(lesson=quiz_lesson, passing_score_pct=70)

        q1 = Question.objects.create(quiz=quiz, text="What's the point of this course?", order=1)
        Choice.objects.create(question=q1, text="To check a box", is_correct=False)
        Choice.objects.create(question=q1, text="To apply the concepts on the job", is_correct=True)

        q2 = Question.objects.create(quiz=quiz, text="What should you do if something's unclear?", order=2)
        Choice.objects.create(question=q2, text="Ask in the lesson's discussion thread", is_correct=True)
        Choice.objects.create(question=q2, text="Guess and move on", is_correct=False)

        Lesson.objects.create(section=s2, title="Reference Guide", content_type=Lesson.ContentType.DOCUMENT, order=2)

        enrollment, _ = Enrollment.objects.get_or_create(user=student, course=course)
        services.mark_document_read(enrollment, welcome)

        self.stdout.write(self.style.SUCCESS(f"Seeded '{course_title}' for {org_name}."))
