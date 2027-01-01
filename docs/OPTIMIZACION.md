# Optimización · sincro de clientes

31-dic-2026. **No hay una mejora de velocidad que valga la pena acá:** corre una vez por hora, en horario hábil, y nadie la espera.

| Qué | Hoy | ¿Lo nota alguien? |
|---|---|---|
| Una corrida, sobre 769 | 17 segundos; la más larga, 31,5 | No |
| Responder (`/`) | 5 ms | No |
| Código y estilos que baja el navegador | 232 KB sin comprimir | No |

## Lo que se arregló en esta rama
| Cambio | Antes | Después |
|---|---|---|
| Odoo deja de contestar en medio de una corrida | Quedaba esperando para siempre y trababa las siguientes, sin aviso | A los 5 minutos corta y cierra como «fallida», con el motivo |

## Pendiente
- `@dassa/apps-sdk` apunta en `package.json` a una carpeta que se mudó: corregir la ruta antes de reinstalar.
- Sumar `package-lock.json` al repo, para que instalar dé siempre lo mismo.
