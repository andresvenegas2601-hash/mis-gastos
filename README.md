# Mis Gastos

Aplicación web para registrar gastos personales y ver cuánto se gasta por categoría.
Está hecha **desde cero con Python 3.10+ y solo la biblioteca estándar**: usa
`sqlite3` como base de datos y `http.server` como servidor. La interfaz es un único
archivo HTML con CSS y JavaScript (sin frameworks ni dependencias externas).

## Cómo ejecutar

Desde esta carpeta:

```bash
python app.py
```

Luego abre <http://127.0.0.1:8000> en tu navegador. El archivo `datos.db` se crea
automáticamente junto a `app.py` y, si la tabla está vacía, se cargan 3 gastos de
ejemplo. Para detener el servidor pulsa `Ctrl + C`.

No hay que instalar nada: no se usa `pip install`.

El selector **Moneda** cambia el símbolo y el formato de todos los importes (dólares, pesos y todas las divisas ISO que reconozca el navegador). No convierte los montos ni consulta tasas de cambio; la elección se recuerda en el navegador.

Hay un apartado **Acceso de usuario** con casillas de usuario y contraseña. El usuario de demostración es `demo` / `1234`. Las contraseñas se guardan hasheadas con PBKDF2 (biblioteca estándar) y la sesión se mantiene en una cookie `HttpOnly`; al reiniciar el servidor las sesiones se pierden.

## Ver en GitHub y ejecutar desde Visual Studio Code

Repositorio público: <https://github.com/andresvenegas2601-hash/mis-gastos>

1. Clona o abre la carpeta en Visual Studio Code.
2. Pulsa `F5` (o **Ejecutar > Iniciar depuración**) y elige la configuración **Mis Gastos**.
3. Abre <http://127.0.0.1:8000> en el navegador. Las pruebas también están en la tarea **Ejecutar pruebas**.

## Cómo probar

```bash
python -m unittest -v
```

Las pruebas usan una base de datos temporal y levantan el servidor en un puerto
libre, por lo que no modifican tus datos reales.

## Estructura del proyecto

| Archivo | Función |
| --- | --- |
| `database.py` | Crea `datos.db`, la tabla `gastos` y carga los ejemplos. |
| `services.py` | Validaciones, operaciones CRUD, usuarios y resumen. Usa SQL con `?`. |
| `seguridad.py` | Hash PBKDF2 y comparación segura de contraseñas. |
| `app.py` | Servidor HTTP: página en `/` y API REST en `/api`. |
| `static/index.html` | Interfaz cyberpunk: formulario, búsqueda, resumen, selector de moneda y panel plegable con pestañas **Gastos** (lista vertical) y **Gráficas** (dona y barras). |
| `test_app.py` | Pruebas de servicios y de la API con `unittest`. |

## Entidad Gasto

| Campo | Tipo | Regla |
| --- | --- | --- |
| `id` | entero | Generado automáticamente por SQLite. |
| `descripcion` | texto | Obligatoria, máximo 100 caracteres. |
| `monto` | número | Obligatorio, mayor que 0. |
| `categoria` | texto | Una de: `comida`, `transporte`, `estudio`, `ocio`, `otros`. |
| `fecha` | texto | Fecha válida en formato `AAAA-MM-DD`. |

Los errores de validación devuelven `400` con un mensaje en español; cuando un
registro no existe se devuelve `404`, y cuando no hay sesión activa, `401`.

## Rutas de la API

| Método | Ruta | Descripción |
| --- | --- | --- |
| `GET` | `/api/salud` | Comprueba que el servidor funciona. |
| `POST` | `/api/login` | Verifica usuario/contraseña y abre la sesión. |
| `POST` | `/api/logout` | Cierra la sesión y caduca la cookie. |
| `GET` | `/api/usuario` | Devuelve el usuario activo; responde `401` si no hay sesión. |
| `GET` | `/api/gastos` | Lista todos los gastos. |
| `GET` | `/api/gastos?buscar=texto` | Lista los gastos cuya descripción contiene el texto. |
| `POST` | `/api/gastos` | Crea un gasto con un objeto JSON en el cuerpo. |
| `GET` | `/api/gastos/{id}` | Obtiene un gasto por su id. |
| `PUT` | `/api/gastos/{id}` | Actualiza un gasto (se pueden enviar solo algunos campos). |
| `DELETE` | `/api/gastos/{id}` | Elimina un gasto. |
| `GET` | `/api/resumen` | Devuelve `total`, `cantidad` y `por_categoria`. |

Ejemplo de cuerpo para `POST` o `PUT`:

```json
{
  "descripcion": "Almuerzo",
  "monto": 12500,
  "categoria": "comida",
  "fecha": "2026-03-05"
}
```

Ejemplo de respuesta de `/api/resumen`:

```json
{
  "total": 60700.0,
  "cantidad": 3,
  "por_categoria": {
    "comida": 12500.0,
    "transporte": 3200.0,
    "estudio": 45000.0,
    "ocio": 0.0,
    "otros": 0.0
  }
}
```
