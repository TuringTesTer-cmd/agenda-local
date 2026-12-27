# Lerma Cultural — Android
Aplicación nativa ligera que abre la agenda HTTPS de GitHub Pages dentro de Android WebView.
Android 8.0 (API 26) o posterior. No requiere Chrome ni Firefox como aplicación de inicio.
El contenido de la agenda se sigue actualizando mediante el workflow existente, sin volver a instalar la APK.
Facebook se intenta abrir en su aplicación instalada y, si no hay controlador compatible, en el navegador.
La primera compilación es de prueba, con clave efímera. Para futuras versiones nativas instalables sobre la anterior,
configurar una clave de firma persistente privada (APK_KEYSTORE, APK_KEY_ALIAS, APK_KEY_PASSWORD).
No guardar claves, contraseñas ni archivos de firma en el repositorio. La clave de prueba no se conserva.
Antes de distribuir, verificar en el Pixel y en la Huawei MediaPad T5. La WebView del sistema debe admitir el JavaScript de la agenda.
Compilación: bash android/build.sh (JDK 17, Android SDK 35 y build-tools 35.0.0).
