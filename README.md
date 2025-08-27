# Xizmat Ko'rsatish Platformasi (Service Platform)

Django REST Framework (DRF) va Django Channels asosida qurilgan professional xizmat ko'rsatish platformasi. Bu loyiha mijozlar, ishchilar va adminlar uchun xavfsiz va real vaqtda xizmat ko'rsatish imkonini beradi.

## 🚀 Xususiyatlar

### Autentifikatsiya va Rollar
- **JWT Authentication**: SimpleJWT orqali xavfsiz ro'yxatdan o'tish va login
- **Rol-based Access**: Mijoz, ishchi (mutaxassislik va jins bilan) va admin rollari
- **Xavfsizlik**: Parollar Django'ning o'rnatilgan hasher'i bilan shifrlangan

### To'lov Tizimi
- **Soxta Payment Gateway**: Payme/Click simulyatsiyasi (70% muvaffaqiyat darajasi)
- **Dinamik Narxlash**: Xizmat turi, davomiylik va shoshilinchlik asosida
- **Karta Validatsiyasi**: Luhn algoritmi va format tekshiruvi
- **To'lov Tarihi**: Barcha to'lov urinishlari va natijalar loglangan

### Real Vaqtda WebSocket
- **Django Channels**: `/ws/orders/` orqali real vaqtda aloqa
- **Targeted Notifications**: Ishchi mutaxassislik va jinsiga qarab xabarlar
- **Order Updates**: Real vaqtda buyurtma holati o'zgarishlari
- **Secure Connections**: Faqat autentifikatsiyalangan foydalanuvchilar

### Buyurtma Boshqaruvi
- **Rol-based Access**: Har bir rol o'z buyurtmalarini ko'radi
- **Status Management**: Buyurtma holatlarini kuzatish va yangilash
- **Messaging System**: Mijoz va ishchi o'rtasida xabarlar
- **Rating System**: Bajarilgan ishlarni baholash

## 📋 Talablar

- Python 3.8+
- Django 4.2+
- PostgreSQL (tavsiya etiladi) yoki SQLite
- Redis (WebSocket uchun)

## 🛠 O'rnatish

1. **Repository'ni klonlash**:
```bash
git clone <repository-url>
cd myproject
```

2. **Virtual environment yaratish**:
```bash
python -m venv venv
source venv/bin/activate  # Linux/Mac
# yoki
venv\Scripts\activate  # Windows
```

3. **Dependencies o'rnatish**:
```bash
pip install -r requirements.txt
```

4. **Environment variables sozlash**:
```bash
# .env fayl yarating
SECRET_KEY=your-secret-key-here
DEBUG=True
DATABASE_URL=postgresql://user:password@localhost:5432/dbname
REDIS_URL=redis://localhost:6379
```

5. **Ma'lumotlar bazasini tayyorlash**:
```bash
python manage.py makemigrations
python manage.py migrate
python manage.py createsuperuser
```

6. **Static fayllarni yig'ish**:
```bash
python manage.py collectstatic
```

## 🚀 Ishga tushirish

### Development
```bash
# Redis serverni ishga tushiring
redis-server

# Django serverni ishga tushiring
python manage.py runserver

# Boshqa terminalda Daphne (WebSocket) serverni ishga tushiring
daphne -p 8001 myproject.asgi:application
```

### Production
```bash
# Gunicorn bilan
gunicorn myproject.wsgi:application

# WebSocket uchun Daphne
daphne -p 8001 myproject.asgi:application
```

## 📚 API Hujjatlari

### Authentication Endpoints

#### Ro'yxatdan o'tish
```http
POST /api/auth/register/
Content-Type: application/json

{
    "username": "john_doe",
    "email": "john@example.com",
    "password": "secure_password123",
    "password_confirm": "secure_password123",
    "role": "client"
}
```

**Ishchi uchun qo'shimcha maydonlar**:
```json
{
    "username": "worker_smith",
    "email": "smith@example.com",
    "password": "secure_password123",
    "password_confirm": "secure_password123",
    "role": "worker",
    "specialty": "plumbing",
    "gender": "male",
    "phone_number": "+998901234567"
}
```

**Javob**:
```json
{
    "success": true,
    "message": "User registered successfully",
    "user": {
        "id": 1,
        "username": "john_doe",
        "email": "john@example.com",
        "role": "client"
    },
    "tokens": {
        "access": "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9...",
        "refresh": "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9..."
    }
}
```

#### Login
```http
POST /api/auth/login/
Content-Type: application/json

{
    "email": "john@example.com",
    "password": "secure_password123"
}
```

### Order Endpoints

#### Buyurtma yaratish (faqat mijozlar)
```http
POST /api/orders/create/
Authorization: Bearer <access_token>
Content-Type: application/json

{
    "service_type": "cleaning",
    "title": "Uyni tozalash",
    "description": "3 xonali uyni to'liq tozalash kerak",
    "address": "Toshkent sh., Yunusobod t., 5-mavze",
    "city": "Toshkent",
    "preferred_date": "2024-01-15",
    "preferred_time": "09:00:00",
    "estimated_duration": 4,
    "preferred_gender": "female",
    "urgency": "medium",
    "notes": "Qo'shimcha eslatmalar"
}
```

#### Buyurtmalar ro'yxati
```http
GET /api/orders/
Authorization: Bearer <access_token>

# Filtrlash
GET /api/orders/?status=paid&service_type=cleaning&urgency=high
```

### Payment Endpoints

#### Buyurtma uchun to'lov
```http
POST /api/payments/order/123/pay/
Authorization: Bearer <access_token>
Content-Type: application/json

{
    "card_number": "4111111111111111",
    "expiry_month": "12",
    "expiry_year": "2025",
    "cvv": "123",
    "cardholder_name": "John Doe",
    "payment_method": "card"
}
```

**Muvaffaqiyatli javob**:
```json
{
    "success": true,
    "message": "Payment processed successfully",
    "payment": {
        "id": "550e8400-e29b-41d4-a716-446655440000",
        "order_id": 123,
        "amount": "120.00",
        "status": "success",
        "transaction_id": "TXN_20240115093045_1234"
    },
    "order_status": "paid"
}
```

## 🔌 WebSocket API

### Ulanish
```javascript
const ws = new WebSocket('ws://localhost:8000/ws/orders/');

ws.onopen = function(event) {
    console.log('WebSocket connected');
};

ws.onmessage = function(event) {
    const data = JSON.parse(event.data);
    handleWebSocketMessage(data);
};
```

### Xabar Formatlari

#### Yangi buyurtma (ishchilar uchun)
```json
{
    "type": "new_paid_order",
    "data": {
        "order_id": 123,
        "service_type": "cleaning",
        "title": "Uyni tozalash",
        "price": "120.00",
        "city": "Toshkent",
        "urgency": "medium",
        "client_info": {
            "username": "john_doe"
        }
    }
}
```

#### Buyurtma qabul qilindi (mijozlar uchun)
```json
{
    "type": "order_accepted",
    "data": {
        "order_id": 123,
        "message": "Sizning buyurtmangiz worker_smith tomonidan qabul qilindi",
        "worker_info": {
            "username": "worker_smith",
            "specialty": "cleaning",
            "gender": "female"
        }
    }
}
```

#### To'lov muvaffaqiyatli
```json
{
    "type": "payment_success",
    "data": {
        "order_id": 123,
        "payment_id": "550e8400-e29b-41d4-a716-446655440000",
        "message": "To'lov muvaffaqiyatli! Sizning buyurtmangiz ishchilar uchun mavjud."
    }
}
```

## 🧪 Test

```bash
# Barcha testlarni ishga tushirish
python manage.py test

# Ma'lum app testlari
python manage.py test apps.users
python manage.py test apps.orders
python manage.py test apps.payments

# Coverage bilan
pip install coverage
coverage run --source='.' manage.py test
coverage report
```

## 📊 Ma'lumotlar Bazasi Diagrammasi

### CustomUser
- id (PK)
- username
- email (unique)
- role (client/worker/admin)
- specialty (workers only)
- gender (workers only)
- phone_number
- is_verified
- created_at

### Order
- id (PK)
- client (FK → CustomUser)
- worker (FK → CustomUser, nullable)
- service_type
- title
- description
- price (decimal)
- status
- address
- city
- preferred_date/time
- estimated_duration
- preferred_gender
- urgency
- created_at, updated_at

### Payment
- id (UUID, PK)
- order (FK → Order)
- user (FK → CustomUser)
- amount
- payment_method
- status
- transaction_id
- card_last_four
- created_at, processed_at

## 🔧 Admin Panel

Admin panel orqali quyidagilarni boshqarish mumkin:
- Foydalanuvchilarni ko'rish va boshqarish
- Buyurtmalarni kuzatish
- To'lovlarni nazorat qilish
- Tizim loglarini ko'rish

URL: `/admin/`

## 📝 Loglash

Loyiha barcha muhim hodisalarni loglaydi:
- API so'rovlari va javoblari
- To'lov tranzaksiyalari
- WebSocket ulanishlari
- Xatolar va istisnolar

Loglar `logs/django.log` faylida saqlanadi.

## 🛡 Xavfsizlik

- JWT token authentication
- HTTPS majburiy (production)
- CORS sozlamalari
- Rate limiting
- Input validation
- SQL injection himoyasi
- XSS himoyasi

## 🚀 Deploy

### Docker bilan
```bash
# Dockerfile yarating
docker build -t service-platform .
docker run -p 8000:8000 service-platform
```

### Heroku bilan
```bash
heroku create your-app-name
heroku addons:create heroku-postgresql:hobby-dev
heroku addons:create heroku-redis:hobby-dev
git push heroku main
```

## 🤝 Hissa qo'shish

1. Fork qiling
2. Feature branch yarating (`git checkout -b feature/AmazingFeature`)
3. Commit qiling (`git commit -m 'Add some AmazingFeature'`)
4. Push qiling (`git push origin feature/AmazingFeature`)
5. Pull Request oching

## 📄 Litsenziya

Bu loyiha MIT litsenziyasi ostida tarqatiladi. Batafsil ma'lumot uchun `LICENSE` faylini ko'ring.

## 📞 Aloqa

Loyiha muallifi: [Sizning ismingiz]
Email: your.email@example.com
Loyiha havolasi: [https://github.com/yourusername/service-platform](https://github.com/yourusername/service-platform)

## 📈 Kelajakdagi rejalar

- [ ] Mobile app API
- [ ] Advanced analytics
- [ ] Multi-language support
- [ ] AI-powered worker matching
- [ ] Video call integration
- [ ] Advanced payment methods
- [ ] Geolocation services