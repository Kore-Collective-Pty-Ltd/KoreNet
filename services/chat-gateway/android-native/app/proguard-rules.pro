# OkHttp / Okio ship their own rules; keep the SSE model classes intact so
# reflection-free JSON decoding still matches field names after shrinking.
-keep class cloud.korenet.chat.data.** { *; }
