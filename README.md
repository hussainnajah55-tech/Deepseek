# نظام إشارات التداول بالذكاء الاصطناعي

تطبيق ويب يعطي إشارات شراء/بيع بناء على تحليل الذكاء الاصطناعي للأسواق المالية.

## المميزات

- 📊 جلب بيانات حية من Binance
- 🤖 تحليل ذكي باستخدام مؤشرات RSI, MACD, والمتوسطات المتحركة
- 🎯 إشارات شراء/بيع واضحة
- 📈 رسوم بيانية متقدمة ومع interactive
- ⚡ تحديث تلقائي للبيانات

## طريقة التشغيل

### النشر على Hugging Face Spaces

1. انشئ Space جديد على Hugging Face
2. اختر SDK: Streamlit
3. ارفع هذه الملفات:
   - `streamlit_app.py`
   - `requirements.txt`
4. انتظر حتى finish البناء

### التشغيل محلياً

```bash
pip install -r requirements.txt
streamlit run streamlit_app.py
