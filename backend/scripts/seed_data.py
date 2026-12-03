"""Demo dataset for `make db-seed` (plan §9 task 3, Appendices A + B).

All clinical content here is MOCK DATA for development and demos — the content
reviewer must review/publish each catalogue entry before any real clinical use.
"""

from typing import Any

# --- Demo credentials (documented per task 3 done-when) ---------------------
DEMO_PASSWORD = "Demo1234!"
DEMO_CLINIC_NAME = "Meridian Physiotherapy"
DEMO_CLINIC_TIMEZONE = "America/New_York"
# Consent policy version the onboarding UI presents (frontend POLICY_VERSION).
DEMO_POLICY_VERSION = "2026-11-01"

DEMO_USERS: list[dict[str, str]] = [
    {"email": "admin@demo.physio.ai", "name": "Alex Morgan", "role": "ADMIN"},
    {"email": "clinician@demo.physio.ai", "name": "Dr. Jordan Reyes", "role": "CLINICIAN"},
    {"email": "reviewer@demo.physio.ai", "name": "Sam Whitfield", "role": "CONTENT_REVIEWER"},
    {"email": "patient@demo.physio.ai", "name": "Maya Chen", "role": "PATIENT"},
]

# --- Appendix A — seed pathway taxonomy (mock, reviewer-editable) ------------
PATHWAYS: list[dict[str, Any]] = [
    {
        "name": "ACL reconstruction rehab",
        "body_region": "Knee",
        "description": "Post-operative rehabilitation following ACL reconstruction.",
        "stages": [
            (1, "Acute/ROM protection", "Full knee extension, swelling control, protected gait"),
            (2, "Strength foundation", "Quadriceps activation, single-leg control at 0-45 degrees"),
            (3, "Dynamic control", "Single-leg strength, hopping and landing mechanics"),
            (4, "Return to sport", "Sport-specific deceleration, cutting, clearance testing"),
        ],
    },
    {
        "name": "Patellofemoral pain",
        "body_region": "Knee",
        "description": "Anterior knee pain management and progressive loading.",
        "stages": [
            (1, "Symptom control", "Pain during daily activities below 3/10"),
            (2, "Proximal strengthening", "Hip and quadriceps strength baseline"),
            (3, "Functional loading", "Stairs, squatting and running without symptom flare"),
        ],
    },
    {
        "name": "Chronic low back pain",
        "body_region": "Lumbar",
        "description": "Recurrent low back pain: mobility, motor control, then loading.",
        "stages": [
            (1, "Pain control & mobility", "Comfortable lumbar range of motion"),
            (2, "Motor control", "Segmental control under light load"),
            (3, "Progressive loading", "Tolerates graded external load"),
            (4, "Functional strength", "Lifting and carrying tolerance restored"),
        ],
    },
    {
        "name": "Subacromial impingement",
        "body_region": "Shoulder",
        "description": "Rotator cuff related shoulder pain, progressive return overhead.",
        "stages": [
            (1, "Symptom control", "Night pain settling, pain-free ADLs"),
            (2, "Scapular control", "Scapular upward rotation during elevation"),
            (3, "Rotator cuff loading", "Isometric then isotonic cuff tolerance"),
            (4, "Return to overhead", "Overhead loading without symptoms"),
        ],
    },
    {
        "name": "Neck pain / cervicogenic",
        "body_region": "Cervical",
        "description": "Mechanical and cervicogenic neck pain.",
        "stages": [
            (1, "Mobility & education", "Full cervical ROM, posture education"),
            (2, "Deep flexor endurance", "10-minute deep flexor holding capacity"),
            (3, "Strength & function", "Full work and desk tolerance"),
        ],
    },
    {
        "name": "Post-op deconditioning",
        "body_region": "General",
        "description": "General deconditioning after surgery or hospitalization.",
        "stages": [
            (1, "Early mobility", "Ambulating household distances independently"),
            (2, "Progressive endurance", "20+ minutes continuous activity"),
        ],
    },
]

# --- Appendix B — seed exercise catalogue (mock, reviewer-reviewed) -----------
# illustration_key maps into the parameterized SVG rig:
# push | pull | hinge | hold_isometric | rotate | brace
EXERCISES: list[dict[str, Any]] = [
    {
        "name": "Chin tucks",
        "category": "Cervical",
        "body_regions": ["cervical"],
        "illustration_key": "rotate",
        "equipment": [],
        "instructions": [
            "Sit or stand tall with your eyes on the horizon.",
            "Gently draw your chin straight back, making a double chin.",
            "Hold the position, feeling a light pull at the base of your skull.",
            "Release slowly and return to neutral.",
        ],
        "precautions": [
            "Stop if you feel dizziness or lightheadedness.",
            "Keep the motion small — do not push into pain.",
        ],
        "sets": (1, 2), "reps": (8, 15), "hold_seconds": (3, 10),
        "default_dosage": {"sets": 1, "reps": 10, "holdSeconds": 5, "restSeconds": 30},
        "progression": {"advance": "Increase hold time by 2s per week once pain-free."},
        "evidence": ["Mock protocol M-CERV-01: deep cervical flexor activation"],
    },
    {
        "name": "Cervical rotations (AROM)",
        "category": "Cervical",
        "body_regions": ["cervical"],
        "illustration_key": "rotate",
        "equipment": [],
        "instructions": [
            "Sit tall with shoulders relaxed.",
            "Slowly turn your head to one side until you feel a gentle stretch.",
            "Pause for a breath, then return to center.",
            "Repeat to the other side, alternating each repetition.",
        ],
        "precautions": [
            "Move slowly and stop before pain.",
            "Avoid shrugging the shoulders during rotation.",
        ],
        "sets": (1, 3), "reps": (8, 15), "hold_seconds": None,
        "default_dosage": {"sets": 2, "reps": 10, "restSeconds": 30},
        "progression": {"advance": "Add reps until the top of the range, then hold end-range 3s."},
        "evidence": ["Mock protocol M-CERV-02: active cervical mobility"],
    },
    {
        "name": "Upper trapezius stretch",
        "category": "Cervical",
        "body_regions": ["cervical", "shoulder"],
        "illustration_key": "hold_isometric",
        "equipment": [],
        "instructions": [
            "Sit tall and place one hand behind your back or hold the chair seat.",
            "Tilt your head away from the anchored side, ear toward the opposite shoulder.",
            "Keep the shoulder of the stretched side depressed.",
            "Hold, then release and switch sides.",
        ],
        "precautions": [
            "Do not pull the head with the hand — let gravity do the work.",
            "Stop if you feel tingling down the arm.",
        ],
        "sets": (2, 4), "reps": (1, 1), "hold_seconds": (20, 40),
        "default_dosage": {"sets": 3, "reps": 1, "holdSeconds": 30, "restSeconds": 30},
        "progression": {
            "advance": "Add gentle overhead reach with the opposite arm once tolerated."
        },
        "evidence": ["Mock protocol M-CERV-03: suboccipital and upper trap mobility"],
    },
    {
        "name": "Scapular retraction setting",
        "category": "Cervical",
        "body_regions": ["cervical", "shoulder"],
        "illustration_key": "pull",
        "equipment": [],
        "instructions": [
            "Sit or stand with arms relaxed at your sides.",
            "Draw your shoulder blades back and slightly down, as if pinching a pencil.",
            "Keep the neck long and do not arch the lower back.",
            "Hold, then release slowly.",
        ],
        "precautions": [
            "Avoid shrugging the shoulders up toward the ears.",
            "Keep the motion at the shoulder blades, not the elbows.",
        ],
        "sets": (1, 3), "reps": (10, 15), "hold_seconds": (3, 10),
        "default_dosage": {"sets": 2, "reps": 12, "holdSeconds": 5, "restSeconds": 30},
        "progression": {"advance": "Progress to band rows once 15 clean reps are easy."},
        "evidence": ["Mock protocol M-SHO-01: scapular setting baseline"],
    },
    {
        "name": "Pelvic tilts",
        "category": "Lumbar",
        "body_regions": ["lumbar"],
        "illustration_key": "rotate",
        "equipment": [],
        "instructions": [
            "Lie on your back with knees bent and feet flat.",
            "Gently flatten your lower back into the floor by tilting the pelvis.",
            "Hold the tilt, keeping breathing relaxed.",
            "Release back to neutral.",
        ],
        "precautions": [
            "Keep the movement small and controlled.",
            "Do not hold your breath.",
        ],
        "sets": (1, 3), "reps": (10, 15), "hold_seconds": (3, 10),
        "default_dosage": {"sets": 2, "reps": 12, "holdSeconds": 5, "restSeconds": 30},
        "progression": {"advance": "Combine with abdominal bracing for motor control stage."},
        "evidence": ["Mock protocol M-LUMB-01: lumbar mobility and control"],
    },
    {
        "name": "Cat–camel",
        "category": "Lumbar",
        "body_regions": ["lumbar", "thoracic"],
        "illustration_key": "rotate",
        "equipment": ["mat"],
        "instructions": [
            "Start on hands and knees, hands under shoulders, knees under hips.",
            "Slowly arch your back up toward the ceiling, letting the head drop.",
            "Then let the belly sink down, gently extending the spine.",
            "Move continuously and rhythmically between the two positions.",
        ],
        "precautions": [
            "Keep the range comfortable — no pushing into pain.",
            "Wrist discomfort: fold the mat or use fists.",
        ],
        "sets": (1, 3), "reps": (8, 15), "hold_seconds": None,
        "default_dosage": {"sets": 2, "reps": 10, "restSeconds": 30},
        "progression": {"advance": "Increase reps for morning mobility routines."},
        "evidence": ["Mock protocol M-LUMB-02: spinal segmental mobility"],
    },
    {
        "name": "Bird-dog",
        "category": "Lumbar",
        "body_regions": ["lumbar", "core"],
        "illustration_key": "brace",
        "equipment": ["mat"],
        "instructions": [
            "Start on hands and knees with a neutral spine.",
            "Brace your abdomen gently.",
            "Extend one arm forward and the opposite leg back.",
            "Hold, return with control, then switch sides.",
        ],
        "precautions": [
            "Keep the hips level — do not let them rotate.",
            "Stop if the lower back starts to sag or hurt.",
        ],
        "sets": (2, 3), "reps": (6, 12), "hold_seconds": (3, 10),
        "default_dosage": {"sets": 3, "reps": 8, "holdSeconds": 5, "restSeconds": 45},
        "progression": {"advance": "Increase hold time before adding reps."},
        "evidence": ["Mock protocol M-LUMB-03: trunk stability progression"],
    },
    {
        "name": "Dead bug",
        "category": "Lumbar",
        "body_regions": ["lumbar", "core"],
        "illustration_key": "brace",
        "equipment": ["mat"],
        "instructions": [
            "Lie on your back with arms up and knees bent at 90 degrees.",
            "Press the lower back gently into the floor.",
            "Lower one arm and the opposite leg toward the floor.",
            "Return to the start and switch sides, keeping the back flat.",
        ],
        "precautions": [
            "The lower back must stay in contact with the floor throughout.",
            "Reduce the lever length if the back lifts.",
        ],
        "sets": (2, 3), "reps": (6, 12), "hold_seconds": None,
        "default_dosage": {"sets": 3, "reps": 8, "restSeconds": 45},
        "progression": {"advance": "Straighten the moving leg for a longer lever."},
        "evidence": ["Mock protocol M-LUMB-04: anti-extension core control"],
    },
    {
        "name": "Glute bridge",
        "category": "Lumbar",
        "body_regions": ["lumbar", "hip"],
        "illustration_key": "hinge",
        "equipment": ["mat"],
        "instructions": [
            "Lie on your back with knees bent and feet hip-width apart.",
            "Drive through the heels and squeeze the glutes to lift the hips.",
            "Hold a straight line from knees to shoulders at the top.",
            "Lower with control, one vertebra at a time.",
        ],
        "precautions": [
            "Do not over-arch the lower back at the top.",
            "Stop if hamstring cramping dominates — reduce range.",
        ],
        "sets": (2, 3), "reps": (10, 15), "hold_seconds": (3, 10),
        "default_dosage": {"sets": 3, "reps": 12, "holdSeconds": 5, "restSeconds": 45},
        "progression": {"advance": "Progress to single-leg bridge after 15 clean reps."},
        "evidence": ["Mock protocol M-LUMB-05: hip extensor activation"],
    },
    {
        "name": "Pendulum swings",
        "category": "Shoulder",
        "body_regions": ["shoulder"],
        "illustration_key": "rotate",
        "equipment": [],
        "instructions": [
            "Lean forward, supporting yourself on a table with the uninvolved arm.",
            "Let the sore arm hang completely relaxed.",
            "Swing the arm gently in small circles, then reverse direction.",
            "Keep the motion driven by the body, not the shoulder muscles.",
        ],
        "precautions": [
            "Keep the arm fully relaxed — no active lifting.",
            "Stop if leaning forward provokes dizziness.",
        ],
        "sets": (1, 3), "reps": (10, 20), "hold_seconds": None,
        "default_dosage": {"sets": 2, "reps": 15, "restSeconds": 30},
        "progression": {"advance": "Transition to assisted wand exercises in symptom control."},
        "evidence": ["Mock protocol M-SHO-02: grade I-II oscillations"],
    },
    {
        "name": "Wall slides (scaption)",
        "category": "Shoulder",
        "body_regions": ["shoulder"],
        "illustration_key": "push",
        "equipment": [],
        "instructions": [
            "Stand with your back, head, and arms against a wall.",
            "Bend the elbows to a goalpost position, backs of the hands on the wall.",
            "Slide the arms slowly overhead as far as comfortable.",
            "Lower back down with the same control.",
        ],
        "precautions": [
            "Keep the ribs down — do not arch the back to gain range.",
            "Stop where the shoulder begins to hitch.",
        ],
        "sets": (2, 3), "reps": (8, 15), "hold_seconds": None,
        "default_dosage": {"sets": 3, "reps": 10, "restSeconds": 45},
        "progression": {"advance": "Add a band for external rotation during the slide."},
        "evidence": ["Mock protocol M-SHO-03: scapulothoracic ascent"],
    },
    {
        "name": "Band external rotation",
        "category": "Shoulder",
        "body_regions": ["shoulder"],
        "illustration_key": "rotate",
        "equipment": ["elastic band"],
        "instructions": [
            "Anchor a light band at waist height.",
            "Stand side-on, elbow bent 90 degrees and tucked at your side.",
            "Rotate the forearm away from the anchor, keeping the elbow pinned.",
            "Return slowly with resistance.",
        ],
        "precautions": [
            "Start with the lightest band — the rotator cuff fatigues quickly.",
            "Do not let the shoulder roll forward.",
        ],
        "sets": (2, 3), "reps": (10, 15), "hold_seconds": None,
        "default_dosage": {"sets": 3, "reps": 12, "restSeconds": 45},
        "progression": {"advance": "Increase band resistance, not reps, once 15 reps are clean."},
        "evidence": ["Mock protocol M-SHO-04: infraspinatus and teres minor loading"],
    },
    {
        "name": "Sleeper stretch",
        "category": "Shoulder",
        "body_regions": ["shoulder"],
        "illustration_key": "hold_isometric",
        "equipment": [],
        "instructions": [
            "Lie on the involved side with the shoulder at 90 degrees.",
            "Bend the elbow to 90 degrees, forearm pointing up.",
            "Use the other hand to gently press the forearm toward the bed.",
            "Hold the stretch, then release.",
        ],
        "precautions": [
            "Use gentle overpressure only — never force the stretch.",
            "Stop if the front of the shoulder pinches.",
        ],
        "sets": (2, 4), "reps": (1, 1), "hold_seconds": (20, 40),
        "default_dosage": {"sets": 3, "reps": 1, "holdSeconds": 30, "restSeconds": 30},
        "progression": {"advance": "Progress only after posterior capsule symptoms settle."},
        "evidence": ["Mock protocol M-SHO-05: posterior capsule mobility"],
    },
    {
        "name": "Prone Y-raise",
        "category": "Shoulder",
        "body_regions": ["shoulder", "thoracic"],
        "illustration_key": "pull",
        "equipment": ["light weight"],
        "instructions": [
            "Lie face down with arms overhead in a Y position, thumbs up.",
            "Lift both arms toward the ceiling, initiating from the shoulder blades.",
            "Hold briefly at the top.",
            "Lower with control.",
        ],
        "precautions": [
            "Keep the neck relaxed and face down.",
            "If the top of the shoulder shrugs, lower the arms to an I position first.",
        ],
        "sets": (2, 3), "reps": (8, 12), "hold_seconds": (2, 5),
        "default_dosage": {"sets": 3, "reps": 10, "holdSeconds": 2, "restSeconds": 45},
        "progression": {"advance": "Add light dumbbells once 12 clean reps are easy."},
        "evidence": ["Mock protocol M-SHO-06: lower trapezius activation"],
    },
    {
        "name": "Quad sets",
        "category": "Knee",
        "body_regions": ["knee"],
        "illustration_key": "hold_isometric",
        "equipment": [],
        "instructions": [
            "Sit or lie with the leg straight out in front.",
            "Tighten the thigh muscle, pushing the back of the knee down.",
            "Keep the toes pulled toward you to lock the knee straight.",
            "Hold, then relax.",
        ],
        "precautions": [
            "Place a small rolled towel under the knee for comfort.",
            "Avoid holding your breath during the contraction.",
        ],
        "sets": (2, 4), "reps": (10, 15), "hold_seconds": (3, 10),
        "default_dosage": {"sets": 3, "reps": 10, "holdSeconds": 5, "restSeconds": 45},
        "progression": {"advance": "Progress to straight leg raise once the quad fires cleanly."},
        "evidence": ["Mock protocol M-KNEE-01: quadriceps activation"],
    },
    {
        "name": "Straight leg raise",
        "category": "Knee",
        "body_regions": ["knee", "hip"],
        "illustration_key": "hinge",
        "equipment": [],
        "instructions": [
            "Lie on your back with one leg straight and the other bent.",
            "Tighten the thigh of the straight leg first (quad set).",
            "Lift the straight leg to about 45 degrees.",
            "Lower slowly without letting the knee bend.",
        ],
        "precautions": [
            "Keep the quad tight so the knee does not wobble.",
            "Stop if the front of the thigh pinches at the hip.",
        ],
        "sets": (2, 3), "reps": (10, 15), "hold_seconds": None,
        "default_dosage": {"sets": 3, "reps": 10, "restSeconds": 45},
        "progression": {"advance": "Add ankle weights or lower the healthy-leg support."},
        "evidence": ["Mock protocol M-KNEE-02: open-chain quadriceps load"],
    },
    {
        "name": "Wall sits",
        "category": "Knee",
        "body_regions": ["knee", "hip"],
        "illustration_key": "hold_isometric",
        "equipment": [],
        "instructions": [
            "Stand with your back against a wall, feet about 40cm out.",
            "Slide down until the knees are at a comfortable angle.",
            "Keep the back flat on the wall and the knees tracking over the toes.",
            "Hold for the prescribed time.",
        ],
        "precautions": [
            "Keep knee pain below 3/10 — raise the angle if it spikes.",
            "Do not slide past 60 degrees without clinician guidance.",
        ],
        "sets": (2, 4), "reps": (1, 1), "hold_seconds": (20, 45),
        "default_dosage": {"sets": 3, "reps": 1, "holdSeconds": 30, "restSeconds": 60},
        "progression": {"advance": "Increase hold time by 5s per week once pain-free."},
        "evidence": ["Mock protocol M-KNEE-03: quadriceps isometric endurance"],
    },
    {
        "name": "Mini squats (0–45°)",
        "category": "Knee",
        "body_regions": ["knee", "hip"],
        "illustration_key": "hinge",
        "equipment": [],
        "instructions": [
            "Stand with feet hip-width apart, hands on a counter for balance.",
            "Bend the knees and hips, sending the hips back.",
            "Descend only to about a quarter squat — no deeper than 45 degrees.",
            "Return to standing, squeezing the glutes at the top.",
        ],
        "precautions": [
            "Keep the heels flat and the knees tracking over the toes.",
            "Reduce depth if the knee pain exceeds 3/10.",
        ],
        "sets": (2, 3), "reps": (10, 15), "hold_seconds": None,
        "default_dosage": {"sets": 3, "reps": 12, "restSeconds": 60},
        "progression": {"advance": "Increase depth gradually toward 60 degrees in later stages."},
        "evidence": ["Mock protocol M-KNEE-04: closed-chain quadriceps control"],
    },
    {
        "name": "Standing hamstring curls",
        "category": "Knee",
        "body_regions": ["knee", "hip"],
        "illustration_key": "hinge",
        "equipment": [],
        "instructions": [
            "Stand tall, holding a counter for balance if needed.",
            "Bend one knee, bringing the heel toward the seat.",
            "Lower the foot back down with control.",
            "Complete all reps on one leg, then switch.",
        ],
        "precautions": [
            "Keep the hips level and facing forward.",
            "Avoid arching the lower back to lift higher.",
        ],
        "sets": (2, 3), "reps": (10, 15), "hold_seconds": None,
        "default_dosage": {"sets": 3, "reps": 12, "restSeconds": 45},
        "progression": {"advance": "Add a light ankle weight once 15 reps are easy."},
        "evidence": ["Mock protocol M-KNEE-05: hamstring co-contraction"],
    },
    {
        "name": "Step-ups (low box)",
        "category": "Knee",
        "body_regions": ["knee", "hip"],
        "illustration_key": "hinge",
        "equipment": ["step"],
        "instructions": [
            "Stand in front of a low step (10–15cm).",
            "Place the whole foot on the step.",
            "Drive through the front leg to step up without pushing off the back leg.",
            "Step down slowly, toe-then-heel.",
        ],
        "precautions": [
            "Use a rail or wall for balance initially.",
            "Keep the knee from caving inward on the step up.",
        ],
        "sets": (2, 3), "reps": (8, 15), "hold_seconds": None,
        "default_dosage": {"sets": 3, "reps": 10, "restSeconds": 60},
        "progression": {"advance": "Increase step height before adding reps."},
        "evidence": ["Mock protocol M-KNEE-06: functional single-leg loading"],
    },
    {
        "name": "Front plank",
        "category": "Core",
        "body_regions": ["core"],
        "illustration_key": "brace",
        "equipment": ["mat"],
        "instructions": [
            "Forearm plank: elbows under shoulders, body in a straight line.",
            "Brace the abdomen gently, as if bracing for a nudge.",
            "Keep the hips level — neither sagging nor piking.",
            "Hold for the prescribed time, breathing steadily.",
        ],
        "precautions": [
            "Drop to the knees if the lower back starts to sag.",
            "Stop before the form breaks — quality over time.",
        ],
        "sets": (2, 4), "reps": (1, 1), "hold_seconds": (15, 45),
        "default_dosage": {"sets": 3, "reps": 1, "holdSeconds": 25, "restSeconds": 60},
        "progression": {"advance": "Extend hold time by 5s once form is solid throughout."},
        "evidence": ["Mock protocol M-CORE-01: anterior core endurance"],
    },
    {
        "name": "Side plank (knees)",
        "category": "Core",
        "body_regions": ["core"],
        "illustration_key": "brace",
        "equipment": ["mat"],
        "instructions": [
            "Lie on your side with knees bent, elbow under the shoulder.",
            "Lift the hips so the line from knee to shoulder is straight.",
            "Hold, keeping the top shoulder stacked over the bottom.",
            "Lower with control and repeat on the other side.",
        ],
        "precautions": [
            "Keep the neck long and eyes forward.",
            "Reduce the hold time rather than letting the hips drop.",
        ],
        "sets": (2, 4), "reps": (1, 1), "hold_seconds": (15, 30),
        "default_dosage": {"sets": 3, "reps": 1, "holdSeconds": 20, "restSeconds": 60},
        "progression": {"advance": "Progress to straight-leg side plank after 30s holds."},
        "evidence": ["Mock protocol M-CORE-02: lateral core endurance"],
    },
    {
        "name": "Side-lying leg lifts (abduction)",
        "category": "Core",
        "body_regions": ["hip", "core"],
        "illustration_key": "hinge",
        "equipment": ["mat"],
        "instructions": [
            "Lie on your side, body straight, resting the head on the arm.",
            "Lift the top leg to about 45 degrees, toes pointing forward.",
            "Pause briefly at the top.",
            "Lower slowly without rolling the pelvis backward.",
        ],
        "precautions": [
            "Keep the leg slightly behind the midline — not in front.",
            "Stop if you feel a pinch at the side of the hip.",
        ],
        "sets": (2, 3), "reps": (10, 15), "hold_seconds": None,
        "default_dosage": {"sets": 3, "reps": 12, "restSeconds": 45},
        "progression": {"advance": "Add a band around the thighs once 15 reps are clean."},
        "evidence": ["Mock protocol M-CORE-03: gluteus medius activation"],
    },
    {
        "name": "Heel raises",
        "category": "Core",
        "body_regions": ["ankle", "core"],
        "illustration_key": "push",
        "equipment": [],
        "instructions": [
            "Stand tall, holding a wall for balance.",
            "Rise onto the balls of both feet as high as comfortable.",
            "Pause at the top.",
            "Lower the heels slowly to the floor.",
        ],
        "precautions": [
            "Keep the weight spread across the big and little toe.",
            "Reduce reps if calf cramping occurs.",
        ],
        "sets": (2, 3), "reps": (12, 20), "hold_seconds": None,
        "default_dosage": {"sets": 3, "reps": 15, "restSeconds": 45},
        "progression": {"advance": "Progress to single-leg heel raises on a step edge."},
        "evidence": ["Mock protocol M-CORE-04: plantar flexor endurance"],
    },
]

REST_SECONDS_RANGE = (30, 60)

# --- Demo patient, assessment and approved plan ------------------------------
DEMO_PATIENT: dict[str, Any] = {
    "history": {
        "structured": {
            "conditions": ["ACL reconstruction (right knee, 6 weeks ago)"],
            "surgeries": ["Right knee ACL reconstruction"],
            "medications": [],
        },
        "free_text": (
            "Sustained the original injury playing football. Surgery 6 weeks "
            "ago, uncomplicated. Attends PT twice weekly since week 2."
        ),
    },
    "goals": {
        "chips": ["Return to football", "No knee instability", "Full right knee flexion"],
        "free_text": "Hoping to be back in training with the club in a few months.",
    },
    "practical_limitations": {
        "items": ["Sedentary desk job", "No home gym equipment"],
        "free_text": "Long work hours — morning sessions work best.",
    },
    "previous_exercise_history": {
        "experiences": [
            "Home quad sets since week 2",
            "Stationary cycling for the last two weeks, 20 minutes",
        ],
        "free_text": "Generally active — football twice weekly before the injury.",
    },
}

DEMO_ASSESSMENT: dict[str, Any] = {
    "subjective": {
        "content": (
            "Reports right knee occasionally aching after long sitting. No "
            "giving way. Sleeping well. Keen to progress strengthening."
        ),
        "source": "ai",
        "confidence": 0.86,
        "needsManualInput": False,
    },
    "objective": {
        "content": (
            "Right knee extension full and pain-free; flexion 120 degrees with "
            "mild end-range tightness. Quad sets with visible good bulk. "
            "Minimal effusion. Single-leg stand 20s steady. SLR controlled."
        ),
        "source": "ai",
        "confidence": 0.81,
        "needsManualInput": False,
    },
    "assessment": {
        "content": (
            "6-week post-op ACLR with good early recovery. Extension restored, "
            "flexion mildly limited. Ready for strength foundation."
        ),
        "source": "ai",
        "confidence": 0.78,
        "needsManualInput": False,
    },
    "plan": {
        "content": (
            "Stage 2 strength foundation: progressive quadriceps and hip "
            "strengthening with criteria-based advancement."
        ),
        "source": "ai",
        "confidence": 0.74,
        "needsManualInput": False,
    },
    "restrictions": [
        {"restriction": "No open-chain knee extension machine", "until": "Stage 3"},
        {"restriction": "No impact activity", "until": "Stage 4"},
        {"restriction": "Pain threshold 3/10 during exercise", "until": "Cleared"},
    ],
    "transcript_text": (
        "So the knee feels pretty good overall... it aches a bit if I sit "
        "through a long meeting but that settles quickly. No catching or "
        "giving way at all. Sleeping is fine. Physio has had me doing the "
        "quad sets at home and bike work... honestly I just want to start "
        "pushing the strength work now. Extension is fully back I think, "
        "flexion still feels tight at the end when I squat down."
    ),
}

DEMO_PLAN_ITEMS: list[dict[str, Any]] = [
    {
        "exercise": "Quad sets",
        "dosage": {"sets": 3, "reps": 10, "holdSeconds": 5, "restSeconds": 45},
        "schedule_days": [0, 1, 2, 3, 4, 5, 6],
        "rationale": "Restores quadriceps activation — foundation for stage 2 loading.",
        "cautions": "Stop if anterior knee pain exceeds 3/10.",
        "progression_note": "Progress to straight leg raise once activation is effortless.",
    },
    {
        "exercise": "Straight leg raise",
        "dosage": {"sets": 3, "reps": 10, "restSeconds": 45},
        "schedule_days": [0, 2, 4, 6],
        "rationale": "Open-chain quad load within the stage 2 strengthening window.",
        "cautions": "Keep the knee locked; stop if the hip flexes to compensate.",
        "progression_note": "Add ankle weight once 15 clean reps are achieved.",
    },
    {
        "exercise": "Glute bridge",
        "dosage": {"sets": 3, "reps": 12, "holdSeconds": 5, "restSeconds": 45},
        "schedule_days": [0, 2, 4],
        "rationale": "Hip extensor strength to offload the recovering knee.",
        "cautions": "Do not over-arch the lower back at the top.",
        "progression_note": "Single-leg bridge in the next revision if tolerated.",
    },
    {
        "exercise": "Mini squats (0–45°)",
        "dosage": {"sets": 3, "reps": 12, "restSeconds": 60},
        "schedule_days": [1, 3, 5],
        "rationale": "Closed-chain quadriceps control within protected range.",
        "cautions": "Knees track over toes; keep depth at or above 45 degrees.",
        "progression_note": "Increase depth toward 60 degrees at the next stage.",
    },
]

# --- Demo feedback history (MOCK) -------------------------------------------------
# Gives the patient app's History tab something to render. The seed logs every
# item scheduled on each of the last DEMO_FEEDBACK_DAYS patient-local days
# (today is left unlogged so the demo patient can log it), as a FULL session
# unless overridden below; the missed days have no logs at all.
DEMO_FEEDBACK_DAYS = 13
DEMO_FEEDBACK_MISSED_DAYS = frozenset({6, 11})
# (days ago, exercise name) → feedback fields.
DEMO_FEEDBACK_OVERRIDES: dict[tuple[int, str], dict[str, Any]] = {
    (2, "Mini squats (0–45°)"): {
        "completion": "PARTIAL",
        "sets_done": 2,
        "reps_done": 12,
        "difficulty": 4,
        "symptom_response": "SAME",
        "symptom_onset": "DURING",
        "symptom_duration": "MINUTES",
        "note": "Knee felt tight on the last set.",
    },
    (4, "Straight leg raise"): {
        "completion": "SKIPPED",
        "barriers": [{"type": "TIME"}],
    },
    (8, "Glute bridge"): {
        "completion": "PARTIAL",
        "sets_done": 2,
        "reps_done": 10,
        "difficulty": 3,
        "symptom_response": "NONE",
        "barriers": [{"type": "UNCLEAR_INSTRUCTIONS", "note": "Unsure how high to lift."}],
    },
    (9, "Mini squats (0–45°)"): {
        "completion": "SKIPPED",
        "symptom_response": "WORSE",
        "symptom_onset": "NEXT_DAY",
        "symptom_duration": "HOURS",
        "barriers": [{"type": "PAIN"}],
    },
}
