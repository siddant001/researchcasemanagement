"""Create obviously synthetic demo data: 200 cases + one user per role.

Passwords come from DEMO_ADMIN_PASSWORD / DEMO_RESEARCHER_PASSWORD /
DEMO_INTERN_PASSWORD environment variables; when unset, fixed demo-only
values are used and a warning is printed. NEVER use these users in a real
deployment.

Every generated record is marked as synthetic in its summary so nobody can
mistake it for real data.
"""
import os
import random

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from accounts.models import User
from cases.models import (
    Collection,
    Construct,
    Note,
    ResearchCase,
    Theme,
    ValidationRecord,
    VariableDefinition,
)
from cases.services import allocate_case_id

THEMES = [
    ("Cognitive Development", "How thinking and reasoning change over the lifespan."),
    ("Decision Making", "Judgement, choice architecture and risk behaviour."),
    ("Social Cognition", "Understanding others: perspective taking, trust, cooperation."),
    ("Emotion Regulation", "Strategies people use to manage emotional states."),
    ("Educational Psychology", "Learning, motivation and classroom processes."),
    ("Behavioural Health", "Health-related behaviours and psychological wellbeing."),
]

CONSTRUCTS = [
    "Working Memory", "Inhibition", "Cognitive Flexibility", "Theory of Mind",
    "Self-Efficacy", "Resilience", "Attachment Style", "Achievement Motivation",
    "Risk Perception", "Metacognition",
]

COLLECTIONS = [
    ("Emotion Regulation Pilot", None),
    ("School Cohort", "Emotion Regulation Pilot"),
    ("Community Cohort", "Emotion Regulation Pilot"),
    ("Cognitive Architecture Study", None),
    ("Adult Sample", "Cognitive Architecture Study"),
    ("Archived Pilots", None),
]

VARIABLES = [
    ("Sleep hours (self-reported)", "NUMBER", "", "Average nightly sleep reported by the participant."),
    ("Preferred coping strategy", "CATEGORY", "Reappraisal\nSuppression\nSeeking support\nAvoidance",
     "Dominant strategy reported in interview."),
    ("Attention difficulties reported", "BOOLEAN", "", "Yes/No flag noted by the documenting researcher."),
    ("Group session count", "NUMBER", "", "Number of group sessions attended."),
]

TITLE_PARTS_A = [
    "Attention regulation", "Working memory drift", "Risk evaluation", "Perspective taking",
    "Emotion labelling", "Goal persistence", "Inhibitory control", "Social trust",
    "Decision fatigue", "Self-efficacy shifts", "Metacognitive monitoring", "Peer influence",
]
TITLE_PARTS_B = [
    "during classroom transitions", "in family decision settings", "across adolescence",
    "in community programme settings", "during structured play", "in self-report narratives",
    "in clinical interview data", "across peer group interactions", "in laboratory tasks",
    "in longitudinal follow-ups", "during unstructured observation", "in questionnaire responses",
]

SETTINGS = ResearchCase.Setting.choices
SOURCES = ResearchCase.SourceType.choices
CONSENTS = ResearchCase.ConsentStatus.choices
AGE_BANDS = ResearchCase.AgeGroup.choices


class Command(BaseCommand):
    help = "Seed obviously synthetic demo data (200 cases, one demo user per role)."

    def add_arguments(self, parser):
        parser.add_argument("--count", type=int, default=200)
        parser.add_argument(
            "--clear",
            action="store_true",
            help="Delete existing demo users, cases and taxonomy objects first.",
        )

    def handle(self, *args, **options):
        random.seed(2024)  # deterministic demo data
        count = options["count"]

        if options["clear"]:
            self.stdout.write("Clearing existing demo data…")
            ResearchCase.objects.all().delete()
            Collection.objects.all().delete()
            VariableDefinition.objects.all().delete()
            Theme.objects.all().delete()
            Construct.objects.all().delete()
            User.objects.filter(username__in=["demo.admin", "demo.researcher", "demo.intern"]).delete()

        users = self._create_users()
        themes = [Theme.objects.get_or_create(name=n, defaults={"description": d})[0] for n, d in THEMES]
        constructs = [Construct.objects.get_or_create(name=n)[0] for n in CONSTRUCTS]
        collections = {}
        for name, parent in COLLECTIONS:
            parent_obj = collections.get(parent) if parent else None
            collections[name], _created = Collection.objects.get_or_create(name=name, parent=parent_obj)
        variables = []
        for name, vtype, choices, desc in VARIABLES:
            var, _created = VariableDefinition.objects.get_or_create(
                name=name,
                defaults={
                    "variable_type": vtype,
                    "category_choices": choices,
                    "description": desc,
                    "created_by": users["researcher"],
                },
            )
            variables.append(var)

        now = timezone.localdate()
        researchers = [users["researcher"], users["admin"]]
        statuses = (
            [ResearchCase.Status.DRAFT] * 20
            + [ResearchCase.Status.SUBMITTED] * 15
            + [ResearchCase.Status.VALIDATED] * 55
            + [ResearchCase.Status.RETURNED] * 10
        )

        self.stdout.write(f"Creating {count} synthetic cases…")
        for _i in range(count):
            author = random.choice([users["intern"], users["intern"], users["researcher"]])
            status = random.choice(statuses)
            year = random.randint(2023, now.year)
            month = random.randint(1, 12)
            title = f"{random.choice(TITLE_PARTS_A)} {random.choice(TITLE_PARTS_B)}"
            summary = (
                "SYNTHETIC DEMO RECORD — generated for prototype evaluation; contains no real personal data. "
                f"{random.choice(TITLE_PARTS_A)} was documented for a participant in the "
                f"{random.choice(AGE_BANDS)[1]} band. The narrative describes generic research observations only."
            )
            case = ResearchCase(
                case_id=allocate_case_id(now.year),
                title=title,
                summary=summary,
                age_group=random.choice(AGE_BANDS)[0],
                record_year=year,
                record_month=month,
                source_type=random.choice(SOURCES)[0],
                setting=random.choice(SETTINGS)[0],
                consent_status=random.choice(CONSENTS)[0],
                documentation_notes="Synthetic documentation note: data shared with the centre after anonymisation review.",
                status=status,
                created_by=author,
            )
            case.save()
            case.themes.set(random.sample(themes, k=random.randint(1, 3)))
            case.constructs.set(random.sample(constructs, k=random.randint(1, 4)))
            if random.random() < 0.8:
                case.collections.set(random.sample(list(collections.values()), k=random.randint(1, 2)))
            case.tags.set(self._make_tags(random.randint(1, 4)))

            for var in variables:
                if random.random() < 0.85:
                    if var.variable_type == VariableDefinition.VariableType.NUMBER:
                        case.variable_values.create(
                            definition=var, value_number=round(random.uniform(2, 12), 1)
                        )
                    elif var.variable_type == VariableDefinition.VariableType.CATEGORY:
                        case.variable_values.create(
                            definition=var, value_category=random.choice(var.choices_list)
                        )
                    else:
                        case.variable_values.create(
                            definition=var, value_boolean=random.random() < 0.4
                        )

            for _ in range(random.randint(0, 3)):
                Note.objects.create(
                    case=case,
                    author=random.choice(researchers),
                    body="Synthetic note: classification discussed in the weekly review meeting. (demo data)",
                )

            if status == ResearchCase.Status.VALIDATED:
                validator = random.choice(researchers)
                case.validated_by = validator
                case.validated_at = case.created_at
                case.save(update_fields=["validated_by", "validated_at"])
                ValidationRecord.objects.create(
                    case=case, validator=validator,
                    decision=ValidationRecord.Decision.VALIDATED,
                    comment="Synthetic validation record (demo data).",
                )
            elif status == ResearchCase.Status.RETURNED:
                ValidationRecord.objects.create(
                    case=case, validator=random.choice(researchers),
                    decision=ValidationRecord.Decision.RETURNED,
                    comment="Synthetic comment: please expand the summary and re-check the age band. (demo data)",
                )

        self.stdout.write(self.style.SUCCESS(
            f"Done. {count} synthetic cases, {len(themes)} themes, {len(constructs)} constructs, "
            f"{len(collections)} collections, {len(variables)} variable definitions."
        ))
        self.stdout.write(self.style.WARNING(
            "Demo logins: demo.admin / demo.researcher / demo.intern — passwords from DEMO_*_PASSWORD "
            "env vars or printed defaults above. Demo passwords are NOT safe for production."
        ))

    def _create_users(self) -> dict:
        env_passwords = {
            "admin": os.environ.get("DEMO_ADMIN_PASSWORD"),
            "researcher": os.environ.get("DEMO_RESEARCHER_PASSWORD"),
            "intern": os.environ.get("DEMO_INTERN_PASSWORD"),
        }
        # SA-007: never create accounts with the hardcoded demo passwords on a
        # production (DEBUG=False) deployment — a live admin login with a
        # publicly known password is exactly what this platform must avoid.
        if not settings.DEBUG and not all(env_passwords.values()):
            raise CommandError(
                "Refusing to seed demo accounts with hardcoded fallback passwords while "
                "DEBUG=False. Set DEMO_ADMIN_PASSWORD, DEMO_RESEARCHER_PASSWORD and "
                "DEMO_INTERN_PASSWORD in the environment, or run locally with DEBUG=True."
            )
        passwords = {
            "admin": env_passwords["admin"] or "Demo-Admin-2024!",
            "researcher": env_passwords["researcher"] or "Demo-Researcher-2024!",
            "intern": env_passwords["intern"] or "Demo-Intern-2024!",
        }
        if not all(env_passwords.values()):
            self.stdout.write(self.style.WARNING(
                f"DEMO_*_PASSWORD not set — using demo defaults: admin='{passwords['admin']}', "
                f"researcher='{passwords['researcher']}', intern='{passwords['intern']}'"
            ))
        users = {}
        specs = [
            ("demo.admin", User.Role.ADMIN, passwords["admin"]),
            ("demo.researcher", User.Role.RESEARCHER, passwords["researcher"]),
            ("demo.intern", User.Role.INTERN, passwords["intern"]),
        ]
        for username, role, password in specs:
            user, created = User.objects.get_or_create(
                username=username, defaults={"role": role, "is_staff": role == User.Role.ADMIN}
            )
            if created or not user.check_password(password):
                user.set_password(password)
                user.role = role
                user.is_staff = role == User.Role.ADMIN
                user.save()
            users[role.lower()] = user
        return users

    def _make_tags(self, k: int) -> list:
        pool = ["pilot", "follow-up", "interview-based", "questionnaire", "school-sample",
                "adult", "adolescent", "archived", "pilot-phase-2", "needs-review"]
        from cases.models import Tag

        return [Tag.objects.get_or_create(name=t)[0] for t in random.sample(pool, k=k)]
