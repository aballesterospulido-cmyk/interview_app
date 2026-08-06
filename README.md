# Dashboard y Github

Para acceder al dashboard ingresa a este link --> https://interviewap.streamlit.app/

Para acceder al repositorio github ingresa a este link --> https://github.com/aballesterospulido-cmyk/interview_app


## Funcionamiento del repositorio

El repositorio se encuentra directamente vinculado a streamlit que ejecuta 'streamlit_app.py', el cual depende del archivo 'etl.py' donde se encuentra resumido el proceso de extracción, transformación y limpieza pedido por el ejercicio, para ejecutar el dashboard, solo hace falta entrar al link. 
Los demas archivos provenian en la prueba y/o son necesarios para el funcionamiento de streamlit/github

-etl.py
Es la versión limpia y procesada de el proceso de tratamiento de datos, desde su extracción del servidor hasta el merge final para proveer una tabla de datos maestra que al final puede ser extraida en archivo local, enviada a un almacenamiento en la nube, SQL o como en este caso ser utilizada en una app, para generar un reporte.

-etl_full.ipynb
Es la versión inicial de el proceso de pensamiento que me llevó a sacar las conclusiones y guiar todo el análisis, cuenta con comentarios propios y muestra más información que utilicé para tomar algunas decisiones.

-output.csv
Resultado final del proceso etl_full, este se puede obtener después de ejecutar todo el notebook (con el servidor arriba).

-streamlit_app.py
Aplicación que ejecuta el dashboard, está vinculada a streamlit cloud, por lo cual solo hace falta ingresar al link: https://interviewap.streamlit.app/

Estructura tabla datos maestra final

id_principal - Id en tabla 'carts'
userId - Id en tabla 'Users'
totalProducts - Total de productos (carts)
productId - Id en tabla product
quantity - Cantidad del producto (carts)
price_x - Precio del producto (carts)
orderDate - Fecha de la orden (carts)
status - Estado de la orden (carts)
channel - Canal de compra (carts)
revenue - Ingresos (formula)
id_x - Id en tabla 'Users'
firstName - Nombre del usuario (users)
lastName - Apellido del usuario (users)
country - País registrado (users)
retailerType - Tipo de usuario (users)
id_y - Id en tabla 'products'
title - Nombre del producto (products)
category - Categoría del producto (products)
brand - Marca del producto (products)
price_y - Precio del producto (products)
discountPercentage -  Descuento aplicado (products)
sku - SKU (products)
stock - Cantidad en inventario (products)
rating - Calificación del producto (products)
reviews - Cantidad de reseñas (products)
priceSegment - Segmento del precio (formula)
