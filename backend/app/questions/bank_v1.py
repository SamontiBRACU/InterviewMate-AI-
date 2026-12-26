"""Built-in question bank, version 1. Migration 0002 loads it: add changes in a new migration, do not edit."""
import uuid

# (category, job tag, language, questions from easiest to hardest)
_BANK = [
    ("hr", None, "en", [
        "Tell me about yourself.", "Why are you interested in this position?",
        "What are your greatest strengths?", "What is one weakness you are working on, and how?",
        "Where do you see yourself in three years?", "Why should we choose you over other candidates?",
        "What kind of work environment helps you do your best?", "How do you handle feedback you disagree with?",
        "What are your salary expectations, and how did you arrive at them?",
        "What would you do in your first ninety days in this role?",
    ]),
    ("behavioral", None, "en", [
        "Describe a time you worked in a team. What was your part?", "Tell me about a goal you set and reached.",
        "Describe a mistake you made and what you learned from it.",
        "Tell me about a time you had to learn something quickly.",
        "Describe a conflict with a teammate and how you handled it.",
        "Tell me about a deadline you were at risk of missing. What did you do?",
        "Describe a time you persuaded someone to change their mind.",
        "Tell me about a time you took the lead without being asked.",
        "Describe a decision you made with incomplete information.",
        "Tell me about a time you failed to meet someone's expectations.",
    ]),
    ("communication", None, "en", [
        "Introduce yourself to a new team in about one minute.", "Describe your daily routine.",
        "Explain a hobby to someone who has never heard of it.",
        "Describe a place that matters to you and why.", "Explain how you would politely decline a request.",
        "Summarise something you recently read or watched.",
        "Explain a difficult idea from your field to a ten-year-old.",
        "How would you tell a client that their work will be late?",
        "Argue for an opinion you hold, then give the best argument against it.",
        "How would you calm a frustrated customer who will not let you finish?",
    ]),
    ("academic", None, "en", [
        "Which course did you enjoy most, and why?", "Describe a project you completed during your studies.",
        "What topic in your field would you like to study further?",
        "How do you plan your study time when several deadlines collide?",
        "Describe a concept you found hard and how you came to understand it.",
        "How do you judge whether a source is reliable?", "What was the main limitation of your final project?",
        "How would you design a study to test an idea you have?",
        "Describe an open problem in your field and why it is hard.",
        "Defend one methodological choice you made and name an alternative.",
    ]),
    ("admission", None, "en", [
        "Why do you want to study this subject?", "Tell us about your academic background.",
        "Why have you chosen this university?", "What do you do outside your studies?",
        "What will you contribute to the university community?",
        "Describe a challenge that affected your studies and how you responded.",
        "What are your plans after completing this programme?",
        "Which part of the curriculum interests you most, and why?",
        "What research or project would you like to pursue here?",
        "If you were not admitted, what would you do next and why?",
    ]),
    ("technical", None, "en", [
        "Which tools do you use most in your work, and why?", "Walk me through how you complete a typical task.",
        "How do you check the quality of your own work?", "Describe a technical problem you solved.",
        "How do you keep your skills up to date?",
        "Explain a core method in your field and when not to use it.",
        "How do you decide between two possible solutions?",
        "Describe how you would investigate a problem nobody can reproduce.",
    ]),
    ("technical", "software", "en", [
        "What is the difference between a list and a set?", "What does version control give a team?",
        "Explain the difference between an SQL inner join and a left join.",
        "What happens when you enter a URL in a browser and press Enter?",
        "How would you find the cause of a slow database query?",
        "Explain authentication and authorization with an example.",
        "How would you design a service that sends a large number of emails reliably?",
        "What causes a race condition, and how would you prevent one?",
    ]),
    ("hr", "teaching", "en", [
        "Why do you want to teach?", "How would you begin your first class with new students?",
        "How do you help a student who is falling behind?", "How do you handle a disruptive student?",
        "How would you explain the same topic to beginners and advanced learners?",
    ]),
    ("academic", "research", "en", [
        "What research topic interests you, and why?", "Describe your experience with literature reviews.",
        "How do you keep your data and experiments reproducible?",
        "What would you do if your results contradicted your hypothesis?",
        "Describe a limitation of a study you worked on or read closely.",
    ]),
    ("hr", None, "bn", [
        "নিজের সম্পর্কে বলুন।", "এই পদে আপনি কেন আগ্রহী?", "আপনার সবচেয়ে বড় শক্তি কী?",
        "আপনার কোন দুর্বলতা নিয়ে কাজ করছেন, এবং কীভাবে?", "তিন বছর পরে নিজেকে কোথায় দেখতে চান?",
    ]),
    ("behavioral", None, "bn", [
        "দলে কাজ করার একটি অভিজ্ঞতা বলুন। আপনার ভূমিকা কী ছিল?", "আপনি অর্জন করেছেন এমন একটি লক্ষ্যের কথা বলুন।",
        "আপনার করা একটি ভুল এবং তা থেকে কী শিখেছেন বলুন।", "সহকর্মীর সঙ্গে মতবিরোধ কীভাবে সামলেছেন?",
        "সময়সীমা মিস হওয়ার ঝুঁকিতে পড়লে আপনি কী করেছিলেন?",
    ]),
    ("communication", None, "bn", [
        "এক মিনিটে নতুন দলের কাছে নিজের পরিচয় দিন।", "আপনার দৈনন্দিন রুটিন বর্ণনা করুন।",
        "আপনার একটি শখ এমন কাউকে বোঝান যিনি এটি চেনেন না।", "বিনয়ের সঙ্গে কোনো অনুরোধ কীভাবে ফিরিয়ে দেবেন?",
        "কাজ দেরি হবে, এ কথা একজন ক্লায়েন্টকে কীভাবে জানাবেন?",
    ]),
    ("academic", None, "bn", [
        "কোন কোর্সটি আপনার সবচেয়ে ভালো লেগেছে, কেন?", "পড়াশোনার সময় করা একটি প্রকল্প বর্ণনা করুন।",
        "আপনার বিষয়ের কোন দিকটি আরও পড়তে চান?", "তথ্যসূত্র নির্ভরযোগ্য কি না কীভাবে বিচার করেন?",
        "আপনার শেষ প্রকল্পের প্রধান সীমাবদ্ধতা কী ছিল?",
    ]),
    ("admission", None, "bn", [
        "আপনি কেন এই বিষয়ে পড়তে চান?", "আপনার শিক্ষাগত পটভূমি বলুন।", "এই বিশ্ববিদ্যালয় কেন বেছে নিয়েছেন?",
        "পড়াশোনার বাইরে আপনি কী করেন?", "এই প্রোগ্রাম শেষে আপনার পরিকল্পনা কী?",
    ]),
    ("technical", None, "bn", [
        "আপনার কাজে সবচেয়ে বেশি কোন টুল ব্যবহার করেন, কেন?", "একটি সাধারণ কাজ আপনি কীভাবে সম্পন্ন করেন, ধাপে ধাপে বলুন।",
        "নিজের কাজের মান কীভাবে যাচাই করেন?", "আপনার সমাধান করা একটি কারিগরি সমস্যা বর্ণনা করুন।",
        "দুটি সমাধানের মধ্যে কীভাবে একটি বেছে নেন?",
    ]),
]


def rows() -> list[dict]:
    result = []
    for category, job_role, language, texts in _BANK:
        for index, text in enumerate(texts):
            level = ("beginner", "intermediate", "advanced")[index * 3 // len(texts)]
            result.append({
                "id": uuid.uuid5(uuid.NAMESPACE_URL, f"interviewmate:v1:{language}:{text}"),
                "text": text, "category": category, "difficulty": level, "language": language,
                "job_role": job_role, "expected_points": [], "is_active": True,
            })
    return result
