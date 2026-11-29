import io
from fastapi import FastAPI, File, UploadFile, Form
from fastapi.responses import StreamingResponse, JSONResponse, FileResponse
from PIL import Image

# 1. Создаем веб-приложение
app = FastAPI()

# 2. Вспомогательная функция: превращаем текст в цепочку из 0 и 1
# 2. Вспомогательные функции для работы с UTF-8 битами
def text_to_bin(text):
    # Переводим строку в байты UTF-8, а затем каждый байт в 8 бит
    return ''.join(format(b, '08b') for b in text.encode('utf-8'))

def bin_to_text(binary_string):
    # Собираем биты обратно в байты, а байты декодируем в русский текст
    byte_list = [int(binary_string[i:i+8], 2) for i in range(0, len(binary_string), 8)]
    return bytes(byte_list).decode('utf-8', errors='ignore')

# 3. Функция ШИФРОВАНИЯ (Прячем текст в байты картинки)
def hide_text_in_bytes(image_bytes, secret_text):
    img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    
    # Кодируем текст в биты и добавляем маркер конца
    binary_secret = text_to_bin(secret_text) + '1111111111111110'
    
    img_data = list(img.getdata())
    new_data = []
    data_index = 0
    
    for pixel in img_data:
        new_pixel = list(pixel)
        for i in range(3):
            if data_index < len(binary_secret):
                new_pixel[i] = (new_pixel[i] & ~1) | int(binary_secret[data_index])
                data_index += 1
        new_data.append(tuple(new_pixel))
        
    img.putdata(new_data)
    
    output_buffer = io.BytesIO()
    img.save(output_buffer, format="PNG")
    output_buffer.seek(0)
    return output_buffer

# 4. Функция РАСШИФРОВКИ (Достаем текст из битов картинки)
def extract_text_from_bytes(image_bytes):
    img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    binary_data = ""
    
    for pixel in img.getdata():
        for i in range(3):
            binary_data += str(pixel[i] & 1)
            
    # Ищем наш маркер конца сообщения
    end_marker = '1111111111111110'
    marker_position = binary_data.find(end_marker)
    
    if marker_position != -1:
        binary_data = binary_data[:marker_position]
    else:
        return "" # Если маркера нет, значит картинка пустая
        
    # Выравниваем строку до кратных 8 бит (байтов)
    binary_data = binary_data[:(len(binary_data) // 8) * 8]
    
    # Превращаем биты обратно в текст через нашу новую функцию
    return bin_to_text(binary_data)



# 5. НАСТРОЙКА МАРШРУТОВ САЙТА (Эндпоинты)
from fastapi.responses import HTMLResponse

# Отдаем главную страницу при переходе на сайт
@app.get("/", response_class=HTMLResponse)
async def get_index():
    with open("index.html", "r", encoding="utf-8") as f:
        return f.read()


# Обработка кнопки "Зашифровать и Скачать"
@app.post("/encode")
async def encode_image(file: UploadFile = File(...), text: str = Form(...)):
    if not file.filename.lower().endswith('.png'):
        return JSONResponse(status_code=400, content={"error": "Пожалуйста, загрузите файл в формате PNG!"})
    
    file_bytes = await file.read()
    output_img_buffer = hide_text_in_bytes(file_bytes, text)
    
    # Отправляем готовую картинку обратно пользователю, чтобы она автоматически скачалась
    return StreamingResponse(output_img_buffer, media_type="image/png", headers={
        "Content-Disposition": "attachment; filename=secret_image.png"
    })

# Обработка кнопки "Прочитать текст"
@app.post("/decode")
async def decode_image(file: UploadFile = File(...)):
    file_bytes = await file.read()
    try:
        secret_text = extract_text_from_bytes(file_bytes)
        return {"text": secret_text}
    except Exception:
        return JSONResponse(status_code=500, content={"error": "Не удалось прочитать текст. Возможно, файл поврежден."})

# 6. БЛОК АВТОЗАПУСКА (Сервер + ngrok)
if __name__ == "__main__":
    import uvicorn
    from pyngrok import ngrok

    # Запускаем туннель ngrok, чтобы сайт работал через интернет
    try:
        public_url = ngrok.connect(8000).public_url
        print("\n" + "="*60)
        print(f" ВАЖНО! ССЫЛКА ДЛЯ ЖЮРИ (ДЛЯ QR-КОДА):\n {public_url}")
        print("="*60 + "\n")
    except Exception:
        print("\n[Внимание] ngrok не настроен. Сайт будет работать только локально.\n")

    # Запускаем сам сервер uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
