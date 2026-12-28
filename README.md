# Lerma Cultural

Agenda cronológica de eventos culturales en Lerma (Burgos), diseñada para consultar
desde el móvil sin Facebook, sin inicio de sesión y sin instalar una APK.

## Publicación

1. Subir este proyecto al repositorio público, rama `main`.
2. En **Settings → Pages → Build and deployment**, elegir **GitHub Actions**.
3. En **Actions → Actualizar y publicar agenda**, pulsar **Run workflow**.
4. Si el primer despliegue acaba correctamente, abrir la URL de GitHub Pages
   que muestra el job de publicación.

La agenda también se despliega al modificar la rama main. El workflow consulta las
fuentes a las 08:00, 12:00, 16:00 y 20:00, hora de Madrid, incluidos cambios de
horario de verano. Las ejecuciones programadas pueden sufrir retrasos de GitHub.
No hacen falta claves de API ni secretos propios. GitHub proporciona el token
necesario para guardar cambios y desplegar Pages. El workflow requiere permiso
de escritura sobre `main`.

## Android

Abrir la URL publicada en Chrome, pulsar **Instalar app** (o menú de Chrome →
Añadir a pantalla de inicio/Instalar aplicación). La PWA se abre como aplicación,
recupera datos al abrir y volver a primer plano y conserva una copia para uso
sin conexión después de la primera carga. No hay que reinstalarla cuando cambie
la agenda.

## Fuentes

- [CIT Lerma — agenda cultural](https://www.citlerma.com/agenda-cultural/):
  calendario público ICS enlazado desde su web. No necesita cuenta de Google.
- [Junta de Castilla y León — agenda cultural](https://analisis.datosabiertos.jcyl.es/explore/dataset/eventos-de-la-agenda-cultural-categorizados-y-geolocalizados/):
  API pública de datos abiertos, licencia CC BY 4.0, filtrada por localidad
  Lerma y provincia Burgos.
- [Programa navideño de Lerma](https://lospueblosmasbonitosdeespana.org/planifica/navidad/pueblo/lerma):
  fichas y carteles del programa publicado, consultados automáticamente.
- Cultura Burgos: API JSON pública, filtrada por sede Lerma (6825).
- CIT Lerma: API pública de noticias; solo se importan actos con fecha completa y lugar local verificable.
- Ayuntamiento: programas oficiales de Navidad en PDF. Se extraen tablas
  cronológicas y se convierten a WebP las páginas individuales inequívocamente
  asociadas a un acto; los PDF con otro formato se omiten hasta verificarlo.

El importador conserva las fichas vigentes, detecta coincidencias, añade actos
culturales próximos, retira los eventos finalizados y excluye deportes y localidades ajenas.
La agenda y el mapa muestran únicamente eventos de hoy, en curso o futuros; se
conserva un evento de varios días hasta su fecha final inclusive. Si una fuente no
responde, conserva los datos y consulta las demás; si todas fallan, no sobrescribe
ni publica una agenda vacía. La fecha «Última consulta» se actualiza tras una
comprobación satisfactoria de todas las fuentes. Las imágenes se incorporan cuando
hay adjuntos de imagen descargables de los orígenes permitidos; no se generan
carteles ni horarios inventados. Revisar periódicamente las fuentes originales:
no se garantiza cobertura de todos los eventos, cambios de fecha o
cancelaciones que no se anuncien expresamente. No se consulta Facebook
automáticamente porque el acceso a sus publicaciones no está garantizado.

GitHub puede desactivar los workflows programados en repositorios públicos tras
60 días sin actividad. Comprobar su estado en Actions si dejan de ejecutarse.

## Mapa de eventos

La navegación por pestañas y el enlace Facebook CIT están ocultos por defecto.
Para recuperarlos, cambiar `data-extras-enabled="false"` a `"true"` en
`dist/index.html`. La agenda queda visible directamente cuando están desactivados.

El mapa usa Leaflet 1.9.4 (licencia BSD-2-Clause, incluida en `dist/leaflet/LICENSE.txt`)
y cartografía de OpenStreetMap con atribución visible. Las coordenadas de
los lugares del programa inicial proceden de su mapa publicado; la iglesia
de San Juan se contrastó con su ficha en Iglesias cerca. La tabla de lugares
verificados y sus fuentes está en `dist/places.json`.
Se agrupan eventos por lugar, los marcadores reflejan únicamente los eventos
vigentes y se incorporan las coordenadas publicadas por las fuentes cuando están
dentro de Lerma. No se asignan posiciones a eventos sin ubicación verificada.
El mapa no solicita tu ubicación, no da indicaciones de navegación y necesita
conexión para cargar la cartografía. La lista sigue disponible sin mapa.

## Prueba local

Requiere Python 3.10+; para PDF, Poppler (pdftotext y pdftoppm) y cwebp (o ImageMagick).

```bash
python -m unittest discover -s tests
python scripts/update_events.py --dry-run
python scripts/update_events.py
python -m http.server 8000 --directory dist
```

Abrir http://localhost:8000. El contenido público está en `dist/`; el
importador en `scripts/` y las pruebas en `tests/`.

Los carteles y fotografías conservan sus autores y derechos originales. Antes
de difundir material de terceros fuera de la agenda, comprobar sus permisos.
