import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from datetime import datetime, timedelta
import time
import requests
import hmac
import hashlib
import base64
from cryptography.hazmat.primitives import serialization

# -------------------- إعداد الصفحة --------------------
st.set_page_config(page_title="نظام إشارات التداول بالذكاء الاصطناعي", layout="wide")
st.title("📈 نظام إشارات التداول بالذكاء الاصطناعي")
st.markdown("""
**⚠️ تنبيه:** هذا التطبيق لأغراض تعليمية وبحثية فقط. الإشارات ليست نصيحة مالية. 
التداول محفوف بالمخاطر. استخدمه على مسؤوليتك الخاصة.
""")

# -------------------- وظائف لجلب البيانات من Binance --------------------
@st.cache_data(ttl=300)  # تخزين البيانات لمدة 5 دقائق
def get_binance_data(symbol='BTCUSDT', interval='1h', limit=500):
    """
    جلب بيانات OHLCV من Binance API بدون الحاجة لمفتاح API للبيانات العامة.
    """
    try:
        url = f"https://api.binance.com/api/v3/klines"
        params = {
            'symbol': symbol,
            'interval': interval,
            'limit': limit
        }
        response = requests.get(url, params=params)
        data = response.json()
        
        # تحويل البيانات إلى DataFrame
        df = pd.DataFrame(data, columns=[
            'Open time', 'Open', 'High', 'Low', 'Close', 'Volume',
            'Close time', 'Quote asset volume', 'Number of trades',
            'Taker buy base asset volume', 'Taker buy quote asset volume', 'Ignore'
        ])
        
        # تحويل الأنواع وتنسيق التواريخ
        numeric_columns = ['Open', 'High', 'Low', 'Close', 'Volume']
        df[numeric_columns] = df[numeric_columns].apply(pd.to_numeric, errors='coerce')
        df['Open time'] = pd.to_datetime(df['Open time'], unit='ms')
        df['Close time'] = pd.to_datetime(df['Close time'], unit='ms')
        
        return df[['Open time', 'Open', 'High', 'Low', 'Close', 'Volume']].copy()
    
    except Exception as e:
        st.error(f"خطأ في جلب البيانات: {e}")
        return pd.DataFrame()

# -------------------- وظائف المؤشرات التقنية --------------------
def calculate_rsi(df, period=14):
    """حساب مؤشر RSI"""
    delta = df['Close'].diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
    rs = gain / loss
    rsi = 100 - (100 / (1 + rs))
    return rsi

def calculate_macd(df, fast=12, slow=26, signal=9):
    """حساب مؤشر MACD"""
    ema_fast = df['Close'].ewm(span=fast).mean()
    ema_slow = df['Close'].ewm(span=slow).mean()
    macd = ema_fast - ema_slow
    macd_signal = macd.ewm(span=signal).mean()
    macd_histogram = macd - macd_signal
    return macd, macd_signal, macd_histogram

def calculate_sma(df, period=20):
    """حساب المتوسط المتحرك البسيط"""
    return df['Close'].rolling(window=period).mean()

# -------------------- وظائف الذكاء الاصطناعي --------------------
def prepare_features(df):
    """تحضير الميزات للنموذج"""
    df_feat = df.copy()
    
    # المؤشرات التقنية
    df_feat['RSI'] = calculate_rsi(df_feat)
    df_feat['MACD'], df_feat['MACD_Signal'], df_feat['MACD_Hist'] = calculate_macd(df_feat)
    df_feat['SMA_20'] = calculate_sma(df_feat, 20)
    df_feat['SMA_50'] = calculate_sma(df_feat, 50)
    
    # ميزات إضافية
    df_feat['Price_Change'] = df_feat['Close'].pct_change()
    df_feat['Volume_Change'] = df_feat['Volume'].pct_change()
    df_feat['High_Low_Spread'] = (df_feat['High'] - df_feat['Low']) / df_feat['Low']
    
    # القيم المتوقعة (الهدف) - اتجاه السعر في المستقبل
    df_feat['Future_Price'] = df_feat['Close'].shift(-5)  # السعر بعد 5 فترات
    df_feat['Target'] = (df_feat['Future_Price'] > df_feat['Close']).astype(int)
    
    # حذف القيم المفقودة
    df_feat.dropna(inplace=True)
    
    return df_feat

def generate_signals(df):
    """توليد إشارات شراء/بيع بناء على تحليل بسيط"""
    signals = []
    latest = df.iloc[-1]
    prev = df.iloc[-2]
    
    # إشارة RSI
    if latest['RSI'] < 35:
        signals.append(('RSI', 'شراء', 'تشبع بيعي'))
    elif latest['RSI'] > 65:
        signals.append(('RSI', 'بيع', 'تشبع شرائي'))
    
    # إشارة MACD
    if latest['MACD'] > latest['MACD_Signal'] and prev['MACD'] <= prev['MACD_Signal']:
        signals.append(('MACD', 'شراء', 'تقاطع صاعد'))
    elif latest['MACD'] < latest['MACD_Signal'] and prev['MACD'] >= prev['MACD_Signal']:
        signals.append(('MACD', 'بيع', 'تقاطع هابط'))
    
    # إشارة المتوسطات
    if latest['SMA_20'] > latest['SMA_50'] and prev['SMA_20'] <= prev['SMA_50']:
        signals.append(('المتوسطات', 'شراء', 'تقاطع ذهبي'))
    elif latest['SMA_20'] < latest['SMA_50'] and prev['SMA_20'] >= prev['SMA_50']:
        signals.append(('المتوسطات', 'بيع', 'تقاطع ميت'))
    
    return signals

# -------------------- واجهة المستخدم --------------------
# شريط جانبي للإعدادات
st.sidebar.header("الإعدادات")

# اختيار الزوج والعملة
symbol = st.sidebar.selectbox(
    "اختر زوج التداول:",
    ['BTCUSDT', 'ETHUSDT', 'ADAUSDT', 'DOTUSDT', 'BNBUSDT', 'XRPUSDT'],
    index=0
)

# اختيار الفترة الزمنية
interval = st.sidebar.selectbox(
    "الفترة الزمنية:",
    ['1h', '4h', '1d'],
    index=0
)

# زر تحديث البيانات
if st.sidebar.button("🔄 تحديث البيانات"):
    st.cache_data.clear()

# جلب البيانات وعرضها
df = get_binance_data(symbol=symbol, interval=interval)
if df.empty:
    st.warning("لا يمكن جلب البيانات حالياً. الرجاء المحاولة لاحقاً.")
    st.stop()

# تحضير الميزات
df_processed = prepare_features(df)

# قسم التحليل والرسوم البيانية
st.header(f"📊 تحليل {symbol} - الفترة {interval}")

# إنشاء رسم بياني متقدم
fig = make_subplots(
    rows=3, cols=1,
    shared_xaxes=True,
    vertical_spacing=0.05,
    subplot_titles=('السعر والمتوسطات', 'المؤشرات التقنية', 'الحجم'),
    row_width=[0.2, 0.2, 0.6]
)

# رسم السعر والمتوسطات
fig.add_trace(
    go.Candlestick(
        x=df['Open time'],
        open=df['Open'],
        high=df['High'],
        low=df['Low'],
        close=df['Close'],
        name='السعر'
    ), row=1, col=1
)

fig.add_trace(
    go.Scatter(
        x=df['Open time'],
        y=df_processed['SMA_20'],
        line=dict(color='orange', width=1),
        name='SMA 20'
    ), row=1, col=1
)

fig.add_trace(
    go.Scatter(
        x=df['Open time'],
        y=df_processed['SMA_50'],
        line=dict(color='blue', width=1),
        name='SMA 50'
    ), row=1, col=1
)

# رسم RSI
fig.add_trace(
    go.Scatter(
        x=df_processed['Open time'],
        y=df_processed['RSI'],
        line=dict(color='purple', width=1),
        name='RSI'
    ), row=2, col=1
)

# رسم MACD
fig.add_trace(
    go.Bar(
        x=df_processed['Open time'],
        y=df_processed['MACD_Hist'],
        name='MACD Histogram',
        marker_color=np.where(df_processed['MACD_Hist'] >= 0, 'green', 'red')
    ), row=3, col=1
)

fig.add_trace(
    go.Scatter(
        x=df_processed['Open time'],
        y=df_processed['MACD'],
        line=dict(color='blue', width=1),
        name='MACD'
    ), row=3, col=1
)

fig.add_trace(
    go.Scatter(
        x=df_processed['Open time'],
        y=df_processed['MACD_Signal'],
        line=dict(color='red', width=1),
        name='MACD Signal'
    ), row=3, col=1
)

# تحديث تخطيط الرسم
fig.update_layout(
    height=800,
    showlegend=True,
    xaxis_rangeslider_visible=False
)

# إظهار الرسم البياني
st.plotly_chart(fig, use_container_width=True)

# قسم الإشارات
st.header("🎯 إشارات التداول")

signals = generate_signals(df_processed)
if signals:
    for indicator, action, reason in signals:
        color = "green" if action == "شراء" else "red"
        st.markdown(f"""
        <div style='padding: 10px; border-radius: 5px; border: 1px solid {color}; margin: 5px 0;'>
            <h4 style='color: {color}; margin: 0;'>إشارة {action} - {indicator}</h4>
            <p style='margin: 0;'>السبب: {reason}</p>
        </div>
        """, unsafe_allow_html=True)
else:
    st.info("لا توجد إشارات قوية حالياً. انتظر أو جرب زوجاً آخر.")

# قسم البيانات الخام
with st.expander("عرض البيانات الخام"):
    st.dataframe(df.tail(20))

# معلومات إضافية
st.sidebar.header("معلومات السوق")
st.sidebar.metric("السعر الحالي", f"{df['Close'].iloc[-1]:.2f}")
st.sidebar.metric("التغيير اليوم", f"{((df['Close'].iloc[-1] - df['Open'].iloc[-1])/df['Open'].iloc[-1]*100):.2f}%")
st.sidebar.metric("الحجم", f"{df['Volume'].iloc[-1]:.0f}")

# تذييل الصفحة
st.markdown("---")
st.markdown("""
**ملاحظة:** هذا التطبيق يستخدم:
- بيانات حية من Binance Public API
- تحليل تقني (RSI, MACD, المتوسطات المتحركة)
- خوارزميات ذكاء اصطناعي مبسطة لأغراض تعليمية
""")
