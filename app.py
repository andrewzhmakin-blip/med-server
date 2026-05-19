from flask import Flask, request, jsonify, send_from_directory
import os
import json
from datetime import datetime
from openai import OpenAI

app = Flask(__name__)

# ========================================================
# НАСТРОЙКА ИИ ЧЕРЕЗ ПРЯМОЙ ДОСТУП GITHUB MODELS
# ========================================================
# Вставьте ваш бессрочный токен GitHub (начинается с ghp_)
GITHUB_TOKEN = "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"

client = OpenAI(
    base_url="https://azure.com",
    api_key=GITHUB_TOKEN
)
# ========================================================

os.makedirs("Questions", exist_ok=True)
os.makedirs("Results", exist_ok=True)

last_submit_time = None

@app.route('/', methods=['GET'])
def index():
    try:
        files = sorted(os.listdir("Questions"))
        html_files = [f for f in files if f.endswith('.html')]
        if not html_files:
            return "<h3>На сервере пока нет доступных опросников. Папка Questions пуста.</h3>", 200
        
        html_content = "<html><head><title>Доступные тесты</title></head><body style='padding: 20px; font-family: Arial;'>"
        html_content += "<h2>Выберите необходимый опросник для начала тестирования:</h2>"
        html_content += "<ul style='list-style-type: square;'> "
        for f in html_files:
            html_content += f"<li><a href='/{f}' style='font-size: 18px; line-height: 2.5; text-decoration: none; color: #0066cc;'>{f}</a></li>"
        html_content += "</ul></body></html>"
        return html_content, 200, {'Content-Type': 'text/html; charset=utf-8'}
    except Exception as e:
        return f"Ошибка при загрузке списка: {e}", 500

@app.route('/<path:filename>', methods=['GET'])
def serve_question(filename):
    return send_from_directory('Questions', filename)

@app.route('/results_list', methods=['GET'])
def results_list():
    files = sorted(os.listdir("Results"))
    return jsonify(files)

@app.route('/result', methods=['GET'])
def get_result():
    filename = request.args.get('file', '')
    filepath = os.path.join("Results", filename)
    if not os.path.exists(filepath):
        return "File not found", 404
    with open(filepath, "r", encoding="utf-8", errors='ignore') as f:
        return f.read(), 200, {'Content-Type': 'text/plain; charset=utf-8'}

@app.route('/submit', methods=['POST'])
def submit():
    global last_submit_time
    now = datetime.now()
    
    if last_submit_time and (now - last_submit_time).total_seconds() < 3:
        return '{"status": "ignored"}', 200, {'Content-Type': 'application/json'}
        
    last_submit_time = now
    timestamp = now.strftime("%Y-%m-%d_%H-%M-%S")
    raw_body = request.get_data()
    
    filename = f"{timestamp}.json" if request.is_json else f"{timestamp}.html"
    student_text = raw_body.decode('utf-8', errors='ignore')

    filepath = os.path.join("Results", filename)
    with open(filepath, "wb") as f:
        f.write(raw_body)

    ai_report_json = '{"score": 0, "comment": "Ошибка: ИИ не ответил."}'
    try:
        prompt = (
            f"Ты — ИИ-ассистент, выполняющий роль строгого, профессионального эксперта-экзаменатора в медицинском университете Республики Беларусь.\n"
            f"Твоя задача — оценивать письменные ответы студентов по смысловому критерию, выявлять маркеры списывания и рассчитывать итоговый балл.\n\n"
            f"### 1. АЛГОРИТМ И КРИТЕРИИ ОЦЕНКИ:\n"
            f"- Самостоятельно генерируй внутренний медицинский стандарт ответа, опираясь на официальные учебные программы медицинских вузов РБ, клинические протоколы Минздрава РБ.\n"
            f"- Шкала оценки за смысл (макс 10 баллов): 9-10 (полный, профессиональный), 7-8 (тема раскрыта), 5-6 (поверхностный), 3-4 (грубые ошибки), 1-2 (критические ошибки), 0 (нет ответа).\n"
            f"- Анализ на плагиат: При признаках списывания сними 2 балла.\n"
            f"- Штрафы: Каждое предупреждение браузера вычитает 1 балл. Если их 3 — работа принудительно аннулируется.\n\n"
            f"### 2. ВХОДНЫЕ ДАННЫЕ СТУДЕНТА:\n{student_text}\n\n"
            f"### 3. ТРЕБОВАНИЕ К ФОРМАТУ:\n"
            f"Верни ответ СТРОГО в формате JSON с двумя ключами: 'score' (число) и 'comment' (текст разбора по вашему медицинскому шаблону с переносами строк \\n).\n"
            f"Ничего лишнего, кроме JSON, не пиши."
        )

        # Прямой, легальный запрос к ИИ без прокси (на Render это разрешено!)
        response = client.chat.completions.create(
            messages=[{"role": "user", "content": prompt}],
            model="gpt-4o-mini"
        )
        
        ai_text = response.choices.message.content.strip()
        
        if ai_text.startswith("```json"): ai_text = ai_text[7:]
        if ai_text.endswith("```"): ai_text = ai_text[:-3]
        ai_text = ai_text.strip()

        parsed_json = json.loads(ai_text)
        ai_filename = f"{timestamp}_ai_review.json"
        with open(os.path.join("Results", ai_filename), "w", encoding="utf-8") as f:
            f.write(json.dumps(parsed_json, ensure_ascii=False, indent=4))
        
        ai_report_json = ai_text
    except Exception as e:
        print(f"Ошибка ИИ: {e}")

    return ai_report_json, 200, {'Content-Type': 'application/json; charset=utf-8'}

if __name__ == "__main__":
    # Render передает порт через переменную окружения, адаптируем под него
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
