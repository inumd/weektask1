import argparse
import json
import os
import sys
from pathlib import Path

DATA_FILE = Path(__file__).with_name("tasks.json")
DAYS = {
    "пн": "Понеділок", "вт": "Вівторок", "ср": "Середа", "чт": "Четвер",
    "пт": "П’ятниця", "сб": "Субота", "нд": "Неділя",
}


def load_tasks():
    week = {day: [] for day in DAYS}
    if not DATA_FILE.exists():
        return week
    try:
        with open(DATA_FILE, encoding="utf-8") as file:
            data = json.load(file)
        for day in DAYS:
            for task in data.get(day, []):
                week[day].append({"text": str(task["text"]), "done": bool(task["done"])})
    except (ValueError, KeyError, TypeError, AttributeError):
        raise ValueError(f"файл {DATA_FILE.name} пошкоджений")
    return week


def save_tasks(week):
    with open(DATA_FILE, "w", encoding="utf-8") as file:
        json.dump(week, file, ensure_ascii=False, indent=2)


def get_day(value):
    day = value.strip().lower().replace("'", "’")
    for number, (short, name) in enumerate(DAYS.items(), 1):
        if day in (short, name.lower(), str(number)):
            return short
    raise ValueError(f"невідомий день «{value}». Введіть 1-7 або {', '.join(DAYS)}")


def get_index(tasks, value):
    if not tasks:
        raise ValueError("на цей день немає завдань")
    if not value.isdecimal() or not 1 <= int(value) <= len(tasks):
        raise ValueError(f"невалідний номер «{value}». Введіть число від 1 до {len(tasks)}")
    return int(value) - 1


def get_text(words):
    text = " ".join(words).strip()
    if not text:
        raise ValueError("текст завдання не може бути порожнім")
    return text


def add_task(week, args):
    day = get_day(args.day)
    week[day].append({"text": get_text(args.text), "done": False})
    return f"Додано: {DAYS[day]}, завдання №{len(week[day])}"


def show_tasks(week, args):
    days = [get_day(args.day)] if args.day else DAYS
    for day in days:
        info = f"{count_progress(week[day])[2]}%" if week[day] else "немає планів"
        print(f"{DAYS[day]} ({day}) - {info}")
        for number, task in enumerate(week[day], 1):
            mark = "x" if task["done"] else " "
            print(f"  {number}. [{mark}] {task['text']}")


def edit_task(week, args):
    tasks = week[get_day(args.day)]
    index = get_index(tasks, args.number)
    tasks[index]["text"] = get_text(args.text)
    return "Завдання змінено"


def mark_task(week, args):
    tasks = week[get_day(args.day)]
    tasks[get_index(tasks, args.number)]["done"] = args.command == "done"
    return "Позначку оновлено"


def delete_task(week, args):
    tasks = week[get_day(args.day)]
    removed = tasks.pop(get_index(tasks, args.number))
    return f"Видалено: {removed['text']}"


def count_progress(tasks):
    total = len(tasks)
    done = sum(task["done"] for task in tasks)
    percent = round(done / total * 100) if total else 0
    bar = "#" * (percent // 10) + "-" * (10 - percent // 10)
    return done, total - done, percent, bar


def show_stats(week, args):
    print(f"{'День':<11}{'Зроблено':>9}{'Не зроблено':>13}  Прогрес")
    for day, name in DAYS.items():
        done, left, percent, bar = count_progress(week[day])
        result = f"[{bar}] {percent}%" if week[day] else "немає планів"
        print(f"{name:<11}{done:>9}{left:>13}  {result}")

    all_tasks = [task for tasks in week.values() for task in tasks]
    if not all_tasks:
        print("\nНа тиждень ще немає планів")
        return
    done, left, percent, bar = count_progress(all_tasks)
    print(f"\nЗа тиждень: [{bar}]")
    print(f"Зроблено: {done} ({percent}%), не зроблено: {left} ({100 - percent}%)")


def build_parser():
    parser = argparse.ArgumentParser(
        description="TaskHub CLI - планер на тиждень",
        epilog="Дні: пн вт ср чт пт сб нд",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    def command(name, handler, help_text, *arguments):
        sub = subparsers.add_parser(name, help=help_text)
        sub.set_defaults(handler=handler)
        for argument in arguments:
            options = {"text": {"nargs": "*"}}.get(argument, {})
            sub.add_argument(argument, **options)
        return sub

    command("add", add_task, "додати завдання", "day", "text")
    command("show", show_tasks, "показати плани").add_argument("day", nargs="?")
    command("edit", edit_task, "змінити текст", "day", "number", "text")
    command("done", mark_task, "позначити виконаним", "day", "number")
    command("undone", mark_task, "зняти позначку", "day", "number")
    command("delete", delete_task, "видалити завдання", "day", "number")
    command("stats", show_stats, "відсоток виконання")
    return parser


def execute(args):
    week = load_tasks()
    message = args.handler(week, args)
    if message:
        save_tasks(week)
        print(message)


MENU = """--------------------------------------------------
 1 додати      - нове завдання
 2 змінити     - змінити текст
 3 позначити   - позначити виконаним
 4 зняти       - зняти позначку
 5 видалити    - видалити завдання
 6 статистика  - статистика тижня
 0 вихід       - вийти з програми
--------------------------------------------------"""

WORDS = {
    "додати": "1", "add": "1",
    "змінити": "2", "edit": "2",
    "позначити": "3", "done": "3",
    "зняти": "4", "undone": "4",
    "видалити": "5", "delete": "5",
    "статистика": "6", "stats": "6",
    "вихід": "0", "exit": "0",
}

ACTIONS = {
    "1": ("add", add_task),
    "2": ("edit", edit_task),
    "3": ("done", mark_task),
    "4": ("undone", mark_task),
    "5": ("delete", delete_task),
}


def ask_args(command, handler):
    args = argparse.Namespace(command=command, handler=handler)
    args.day = get_day(input("День (1-7 або пн, вт ... нд): "))
    if command != "add":
        tasks = load_tasks()[args.day]
        if not tasks:
            raise ValueError("на цей день немає завдань")
        args.number = input("Номер завдання: ").strip()
        get_index(tasks, args.number)
    if command in ("add", "edit"):
        args.text = [input("Текст завдання: ")]
    return args


def run_menu():
    while True:
        os.system("cls" if os.name == "nt" else "clear")
        week = load_tasks()
        print("=" * 50)
        print("TaskHub - мій тиждень".center(50))
        print("=" * 50)
        show_tasks(week, argparse.Namespace(day=None))
        all_tasks = [task for tasks in week.values() for task in tasks]
        done, left, percent, bar = count_progress(all_tasks)
        print(f"\nТиждень: [{bar}] {percent}% | зроблено: {done}, не зроблено: {left}")
        print(MENU)

        words = input("Ваш вибір (цифра або слово): ").lower().split()
        first = words[0] if words else ""  # "додати завдання" -> "додати"
        choice = WORDS.get(first, first)
        if choice == "0":
            print("До побачення!")
            break
        try:
            if choice == "6":
                show_stats(week, None)
            elif choice in ACTIONS:
                execute(ask_args(*ACTIONS[choice]))
            else:
                raise ValueError("такого пункту немає")
        except ValueError as error:
            print(f"Помилка: {error}")
        input("\nНатисніть Enter, щоб продовжити...")


def main():
    try:
        if len(sys.argv) == 1:
            run_menu()
        else:
            execute(build_parser().parse_args())
    except (KeyboardInterrupt, EOFError):
        print("\nДо побачення!")
    except (ValueError, OSError) as error:
        print(f"Помилка: {error}")
        sys.exit(1)


if __name__ == "__main__":
    main()