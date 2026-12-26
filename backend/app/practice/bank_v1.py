"""Built-in exercises, version 1. Loaded by migration 0004: add changes in a new migration."""
import uuid

LEVELS = ("beginner", "intermediate", "advanced")


def say(title, text, bn, **extra):
    return title, {"text": text, **extra}, bn


def quiz(title, question, options, answer, why, bn, **extra):
    return title, {"question": question, "options": options, "answer": answer, "why": why, **extra}, bn


def listen(title, passage, question, keywords, bn):
    return title, {"passage": passage, "question": question, "keywords": keywords}, bn


# Each list holds two exercises per level, from beginner to advanced.
BANK = {
    "read_aloud": [
        say("A short introduction", "My name is Rafi and I study computer science.", "প্রতিটি শব্দ স্পষ্ট করে পড়ুন।"),
        say("My morning", "I wake up early and walk to the bus stop.", "ধীরে পড়ুন, তাড়াহুড়ো করবেন না।"),
        say("A team project", "Our team finished the project two days before the deadline.", "অর্থ অনুযায়ী ছোট ছোট অংশে থামুন।"),
        say("Asking for time", "Could you give me a moment to think about that question?", "প্রশ্নের শেষে স্বর একটু উঠান।"),
        say("Explaining a choice", "We chose a relational database because the records depend on each other.", "মূল শব্দগুলোতে জোর দিন।"),
        say("Handling criticism", "Although the feedback was difficult to hear, it improved the quality of my work.", "কমার পরে অল্প থামুন।"),
    ],
    "repetition": [
        say("Greeting", "It is nice to meet you.", "শুনে একই ছন্দে বলুন।"),
        say("Thanks", "Thank you for your time today.", "'Thank' শব্দের th ধ্বনি খেয়াল করুন।"),
        say("Strength", "I am good at solving problems step by step.", "শুনে পুরো বাক্যটি একবারে বলুন।"),
        say("Interest", "I have wanted to work here for a long time.", "'wanted to' স্বাভাবিকভাবে জুড়ে বলুন।"),
        say("Trade-off", "The faster option would have cost us far more to maintain.", "ছন্দ ও জোর অনুকরণ করুন।"),
        say("Reflection", "If I had tested it earlier, we would not have missed the error.", "শর্তবাক্যের দুই অংশের মাঝে অল্প থামুন।"),
    ],
    "phoneme": [
        say("The sound /θ/", "I think three things are worth mentioning.", "জিভের ডগা দাঁতের মাঝে রেখে বাতাস ছাড়ুন।", sound="θ"),
        say("The sound /v/", "We have very valuable views.", "নিচের ঠোঁট উপরের দাঁতে ছুঁইয়ে বলুন, 'ভ' নয়।", sound="v"),
        say("The sound /z/", "Those zones are busy on Thursdays.", "গলা কাঁপিয়ে z বলুন, 'জ' নয়।", sound="z"),
        say("The sound /f/", "Fifty files failed to transfer.", "দাঁত ও ঠোঁটের মাঝ দিয়ে বাতাস ছাড়ুন, 'ফ' নয়।", sound="f"),
        say("The sound /ʒ/", "My usual decision is to measure first.", "'usual' ও 'measure' এর মাঝের ধ্বনি নরম ও কম্পিত।", sound="ʒ"),
        say("The sounds /w/ and /v/", "We were wary of every vague answer we received.", "w-তে ঠোঁট গোল করুন, v-তে দাঁত ছোঁয়ান।", sound="w / v"),
    ],
    "minimal_pair": [
        quiz("ship or sheep", "Which word do you hear?", ["ship", "sheep"], 1, "'sheep' has the long /iː/.", "দীর্ঘ ও হ্রস্ব স্বর খেয়াল করুন।", say="sheep"),
        quiz("fan or van", "Which word do you hear?", ["fan", "van"], 0, "/f/ has no voice; /v/ does.", "গলার কম্পন খেয়াল করুন।", say="fan"),
        quiz("sink or think", "Which word do you hear?", ["sink", "think"], 1, "/θ/ is made with the tongue at the teeth.", "th ধ্বনি আলাদা করে শুনুন।", say="think"),
        quiz("bat or bet", "Which word do you hear?", ["bat", "bet"], 0, "/æ/ opens the mouth wider than /e/.", "মুখ কতটা খোলে তা খেয়াল করুন।", say="bat"),
        quiz("coat or caught", "Which word do you hear?", ["coat", "caught"], 0, "'coat' glides from one vowel to another.", "স্বরধ্বনির গড়িয়ে যাওয়া শুনুন।", say="coat"),
        quiz("price or prize", "Which word do you hear?", ["price", "prize"], 1, "'prize' ends in a voiced /z/.", "শেষের s ও z আলাদা করুন।", say="prize"),
    ],
    "word_stress": [
        quiz("hotel", "Which syllable is stressed in 'hotel'?", ["HO-tel", "ho-TEL"], 1, "Stress the second syllable.", "দ্বিতীয় অংশে জোর।", say="hotel"),
        quiz("banana", "Which syllable is stressed in 'banana'?", ["ba-NA-na", "BA-na-na", "ba-na-NA"], 0, "Stress the middle.", "মাঝের অংশে জোর।", say="banana"),
        quiz("develop", "Which syllable is stressed in 'develop'?", ["DE-ve-lop", "de-VE-lop", "de-ve-LOP"], 1, "Stress 'vel'.", "দ্বিতীয় অংশে জোর।", say="develop"),
        quiz("engineer", "Which syllable is stressed in 'engineer'?", ["EN-gi-neer", "en-GI-neer", "en-gi-NEER"], 2, "Words ending in -eer are stressed there.", "শেষ অংশে জোর।", say="engineer"),
        quiz("photography", "Which syllable is stressed in 'photography'?", ["PHO-to-gra-phy", "pho-TOG-ra-phy", "pho-to-GRA-phy"], 1, "Compare PHO-to-graph.", "photograph-এর থেকে জোর সরে যায়।", say="photography"),
        quiz("analytical", "Which syllable is stressed in 'analytical'?", ["a-NAL-y-ti-cal", "AN-a-ly-ti-cal", "an-a-LYT-i-cal"], 2, "The stress falls before -ical.", "-ical এর আগের অংশে জোর।", say="analytical"),
    ],
    "vocabulary": [
        quiz("A stronger verb", "I ___ a small website for a local shop.", ["did", "built", "made up"], 1, "'built' says what you actually did.", "সুনির্দিষ্ট ক্রিয়া ব্যবহার করুন।"),
        quiz("Polite request", "Which is most polite?", ["Send me the file.", "Could you send me the file?", "You send file."], 1, "'Could you' softens a request.", "ভদ্র অনুরোধে 'Could you' ব্যবহার করুন।"),
        quiz("Meaning", "A 'deadline' is...", ["the latest time to finish", "a broken line", "a long meeting"], 0, "It is the time limit.", "কাজ শেষ করার শেষ সময়।"),
        quiz("Professional wording", "Choose the professional phrase.", ["The bug was super annoying.", "The defect delayed our testing.", "The bug was bad."], 1, "It states the effect.", "অনুভূতির বদলে প্রভাব বলুন।"),
        quiz("Precise word", "We need to ___ the risk before launch.", ["mitigate", "militate", "mediate"], 0, "'mitigate' means reduce.", "mitigate মানে ঝুঁকি কমানো।"),
        quiz("Collocation", "The results ___ a clear conclusion.", ["do", "support", "carry out"], 1, "Results support a conclusion.", "শব্দের স্বাভাবিক জোড়া শিখুন।"),
    ],
    "grammar": [
        quiz("Agreement", "Choose the correct sentence.", ["She work here.", "She works here.", "She working here."], 1, "Third person singular takes -s.", "he/she/it-এর সঙ্গে ক্রিয়ায় s যোগ হয়।"),
        quiz("Past tense", "Choose the correct sentence.", ["I did a mistake.", "I made a mistake.", "I make a mistake yesterday."], 1, "We 'make' a mistake.", "'mistake'-এর সঙ্গে make বসে।"),
        quiz("Present perfect", "Choose the correct sentence.", ["I work here since 2024.", "I have worked here since 2024.", "I am work here since 2024."], 1, "Use the present perfect with 'since'.", "since থাকলে have worked।"),
        quiz("Articles", "Choose the correct sentence.", ["I am an engineer.", "I am a engineer.", "I am engineer."], 0, "Use 'an' before a vowel sound.", "স্বরধ্বনির আগে an।"),
        quiz("Third conditional", "Choose the correct sentence.", ["If I knew, I would have told you.", "If I had known, I would have told you.", "If I would know, I told you."], 1, "Use 'had' plus the past participle.", "অতীতের শর্তে had known।"),
        quiz("Inversion", "Choose the correct sentence.", ["Not only we finished early, we saved money.", "Not only did we finish early, but we also saved money.", "Not only did we finished early."], 1, "'Not only' at the start inverts the verb.", "Not only দিয়ে শুরু হলে সহায়ক ক্রিয়া আগে আসে।"),
    ],
    "listen_speak": [
        listen("Meeting time", "The team meeting starts at ten on Monday.", "When is the meeting?", ["ten", "monday"], "শুনে পূর্ণ বাক্যে উত্তর দিন।"),
        listen("New role", "Mina is a teacher. She teaches English to adults.", "What does Mina do?", ["teacher", "english"], "মূল তথ্যগুলো বলুন।"),
        listen("A delay", "The release moved to Friday because testing found a payment error.", "Why was the release delayed, and to when?", ["friday", "payment", "testing"], "কারণ ও নতুন দিন দুটোই বলুন।"),
        listen("A request", "Please send the budget to Karim before lunch and copy the manager.", "What should you do?", ["budget", "karim", "lunch", "manager"], "সব নির্দেশ মনে রাখুন।"),
        listen("Survey result", "Most users liked the design, but many found registration slow and confusing.", "Summarise the finding.", ["design", "registration", "slow"], "ভালো ও খারাপ দুই দিক বলুন।"),
        listen("A decision", "We will keep the current supplier for one year while we compare two cheaper alternatives.", "What was decided?", ["supplier", "year", "alternatives"], "সিদ্ধান্ত ও শর্ত বলুন।"),
    ],
}


def rows() -> list[dict]:
    result = []
    for kind, items in BANK.items():
        for index, (title, content, bn) in enumerate(items):
            result.append({
                "id": uuid.uuid5(uuid.NAMESPACE_URL, f"interviewmate:exercise:v1:{kind}:{title}"),
                "exercise_type": kind, "level": LEVELS[index * 3 // len(items)], "title": title,
                "content": content, "explanation_bn": bn, "is_active": True,
            })
    return result
