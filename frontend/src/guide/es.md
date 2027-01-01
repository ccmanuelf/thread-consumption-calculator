# Guía de uso

Esta calculadora estima el hilo de coser de un estilo: por operación, por prenda y por orden, para cada hilo, con los conos a comprar. Busca una estimación muy buena y realista a partir de buenos valores por defecto, no una cifra exacta. Cada número muestra de dónde vino.

La calculadora se basa en métodos publicados (la geometría de la puntada y las tablas de consumo de los fabricantes de hilo) y sus resultados se han comparado con estudios publicados. Cada valor por defecto es un punto de partida: el Usuario avanzado y el Administrador pueden cambiar cualquiera para que se ajuste a su taller.

## Las pantallas y la barra superior

Las pestañas bajo la barra superior son las pantallas: **Revisión rápida**, **Calcular**, **Resultados guardados**, **Ajustes**, **Cuentas** y **Guía**. Todos los roles ven Revisión rápida, Resultados guardados, Ajustes y la Guía. **Calcular** se muestra al Creador, al Usuario avanzado y al Administrador, no al Lector. **Cuentas** solo se muestra al Administrador, y solo en el modo equipo. Junto a las pestañas la app dice quién es usted (no en la demostración pública): "Modo solo: usted es Administrador", o su nombre y su rol, con **Cerrar sesión** en el modo equipo.

La barra superior tiene los interruptores que comparten todas las pantallas. **API conectada** o **API no disponible** dice si la página llega al backend de la calculadora; se revisa al abrir la página y cada vez que vuelve a ella. **yd · lb** y **m · g** cambian las unidades (en un teléfono angosto este interruptor queda junto a las pestañas). **EN** y **ES** cambian el idioma de las pantallas, los resultados, esta guía y las exportaciones. **Oscuro** enciende o apaga el modo oscuro; la app empieza en claro. **Animación** enciende o apaga las animaciones; empieza apagada cuando su dispositivo pide menos movimiento. La página guarda cada elección en este dispositivo. Si la página no llega a su backend, lo dice: revise que la app esté corriendo y vuelva a cargar la página.

## La revisión rápida

La aplicación abre en **Revisión rápida**, para todos los roles: "¿Cuánto hilo necesita esta orden?" Para cada costura, escriba su **Clase de puntada** (su número ISO, como 504) y su **Largo de costura**, con la unidad del largo (in, cm, mm, m o yd); los dos hacen falta, y cada uno lleva una estrella. **Agregar una costura** agrega otra, y la X junto a **Fila N: costura** quita una. **Más datos** tiene las **Veces por prenda**, la **Densidad de puntada** y el **Grosor del material** de la costura, en las unidades del interruptor (una costura en la que ya escribió conserva las suyas), y su línea dice cuántos tienen un valor. Luego escriba las **Prendas en la orden**. En blanco, un campo de **Más datos** y las prendas toman el valor del sitio, como en **Calcular** (la clase de puntada y el largo no tienen uno en qué apoyarse), y cada costura usa los primeros hilos del catálogo, como una fila nueva. La respuesta es el hilo de la orden en peso, desperdicio incluido, con el hilo por prenda debajo y una línea por hilo si hay varios. Hasta que escriba las prendas, cuenta el valor del sitio y lo dice. Antes de que haya respuesta, la tarjeta dice qué espera: que escriba la clase de puntada y el largo de cada costura, luego "Calculando el hilo de esta orden…" mientras calcula, o que corrija lo indicado al final de los datos.

**Ver cómo se calcula** abre **Lo que usa** (cada valor que tomó la respuesta, un valor del sitio marcado "(por defecto)", el tex y el % de desperdicio de cada hilo, y la versión de ajustes), luego **Cada paso, con los números de esta orden** (los pasos hasta el peso: los conos y el costo quedan para **Calcular**), y **Marcados como estimados** cuando un valor queda marcado. Debajo, el botón aparte **Abrir estas costuras en Calcular, el cálculo completo** pasa la orden a **Calcular** con las mismas cifras; una orden suya que esté ahí se reemplaza, con Deshacer. La revisión rápida nunca guarda: para conservar un resultado, presione **Guardar** en **Calcular**. Primero muestra una orden de muestra, con una nota en la respuesta: "Orden de muestra." y de dónde viene, un estudio publicado sobre puntadas de sobrehilado y de seguridad en mezclilla. Cuando el catálogo de hilos no tiene el hilo de poliéster hilado de 63.5 tex, el hilo del estudio, la nota agrega que las filas toman los primeros hilos del catálogo y que las cifras no son las del estudio. En cuanto cambia algo, la nota dice "El sistema se puede configurar para adaptarse a sus requisitos y a las condiciones de su taller." **Empezar mi propia orden** deja la muestra en una costura vacía, y **Volver a la muestra** la carga otra vez. Su orden se queda mientras cambia de pestaña, hasta que vuelva a cargar la página o cierre la sesión. Un texto que no es un número detiene la respuesta, y la lista bajo los datos nombra la fila y el campo; una clase de puntada que los ajustes no tienen se marca, y la lista la nombra. El Lector ve una nota en su lugar, con **Abrir Resultados guardados**.

El ejemplo: dos costuras, 500 prendas, lo demás con los valores del sitio.

```example
Prendas en la orden: 500
Costura: 301; 60 in
Costura: 504; 25 in × 2
Esperado hilo por prenda en peso: 0.00119 lb
Esperado hilo para la orden en peso: 0.594 lb
```

## Calcular un estilo

Abra **Calcular**. La primera vez muestra una orden de muestra tomada de un estudio publicado sobre puntadas de sobrehilado y de seguridad en mezclilla, con la guía paso a paso encendida. Una nota en la respuesta dice que es una muestra y de dónde viene; cuando el catálogo de hilos no tiene el hilo de poliéster hilado de 63.5 tex, el hilo del estudio, agrega que las filas toman los primeros hilos del catálogo y que las cifras no son las del estudio. Después de cualquier cambio, aunque sea un solo valor, la nota dice "El sistema se puede configurar para adaptarse a sus requisitos y a las condiciones de su taller." Una vez que guardó un resultado, abre con los datos que guardó al último. **Empezar mi propia orden** borra la muestra. **Cargar la muestra** la muestra otra vez; sobre una orden suya, ofrece Deshacer. **Borrar la orden** pregunta "¿Borrar todas las filas de su orden?": presionar otra vez **Borrar la orden** la borra, con Deshacer, y **Seguir editando** (o Escape, o salir de la pregunta) la conserva. Su orden se queda mientras cambia de pestaña. Escriba primero las operaciones del estilo, en **Las operaciones del estilo**, y luego la orden, en **La orden**.

Cada operación es una fila: **Agregar una costura** o **Agregar un evento** agrega una, y la X junto a **Fila N** la quita, con Deshacer. Una costura solo necesita su **Largo de costura**, marcado con una estrella; cada otro campo muestra su valor por defecto en gris, y un campo vacío lo toma: la **Clase de puntada** (con su nombre y su código al lado), las **Veces por prenda**, y el **Hilo de aguja** y el **Hilo de looper** del catálogo. Una costura sin **Nombre** se llama "Operación N" en el resultado. Donde los ajustes tienen máquinas especiales, **Máquina especial** elige una, y la fila toma la clase de puntada asignada a esa máquina: el selector de **Clase de puntada** queda bloqueado mientras hay una máquina elegida, y **Ninguna: elegir clase de puntada** lo devuelve. Cada largo, densidad y grosor tiene su propio selector de unidad: una fila nueva toma las unidades del interruptor, y una fila en la que ya escribió conserva las suyas. La **Densidad de puntada** (SPI o st/cm), el **Grosor del material** (in o mm) y **Razón desde** están en **Ajustar esta costura**, plegados en cada costura hasta que lo abra; su línea dice cuántos tienen un valor, y solo se abre sola cuando un valor pegado necesita revisión.

En **La orden**, **Producto o estilo** (hasta 120 caracteres) y **Descripción** (hasta 240) le dicen a quien lea el reporte a qué prenda pertenecen los números, y **Nombre de la orden** (hasta 120) nombra el cálculo en **Resultados guardados**. La **Cantidad de la orden** va al final: el hilo por prenda no la necesita. La respuesta empieza con el hilo por prenda en peso, todos los hilos juntos, la cifra para una lista de materiales, con la línea "Para:" que nombra el producto, una línea por cada artículo de hilo debajo y el peso de la orden después; se actualiza mientras escribe. Hasta que una costura tiene su largo, la respuesta dice "Escriba el largo de una costura para ver el hilo por prenda". Los conos a comprar están al lado, en **Hilo a comprar**: para cada hilo, su color y su tex, sus conos enteros a comprar, la cuenta exacta, su largo por prenda, y su largo y su peso por orden; antes de que haya respuesta, dice que cada hilo se mostrará ahí con sus conos a comprar. Cuando baja más allá de la respuesta, una barra delgada la mantiene a la vista; presione la barra para volver. Un cálculo lleva como máximo 200 operaciones, cada nombre de hasta 120 caracteres. Cuando algo detiene la respuesta, **La respuesta se detuvo. Corrija esto:** lista cada problema por fila y campo.

Nada se guarda hasta que presiona **Guardar**. El botón dice entonces **Guardado** hasta que cambia algo, una nota dice "Guardado como resultado N.", y las exportaciones aparecen justo bajo la respuesta. Un idioma o un sistema de unidades nuevo muestra entonces ese resultado guardado otra vez en ellos.

Bajo la respuesta, el resultado lista las entradas que tomaron un valor por defecto (**Con valores por defecto**) y el cálculo detrás de cada número, y luego, en el mismo orden que cada reporte: cada hilo por prenda y por orden, con el % de desperdicio de ese hilo sumado una sola vez, su peso y sus conos; la razón de cada operación (metros de hilo por metro de costura) y su hilo neto dividido en aguja, looper y cubierta; las advertencias; y lo que cambió este cálculo. Cada número se redondea al más cercano, con la mitad hacia arriba, dondequiera que se muestre, y las líneas bajo la respuesta suman la respuesta como se muestra (el último paso del cálculo enseña cómo). Un resultado guardado antes de que la app escribiera su cálculo lo dice en lugar de mostrar uno.

El cálculo y las dos tablas completas (**Hilo por artículo**, y **Operaciones**) empiezan plegados, para que la respuesta vaya primero: el cálculo se abre con **Ver cómo se calculó** o **Ver el cálculo**, cada tabla con **Mostrar**, y cada uno se cierra con **Ocultar**. Las entradas que tomaron un valor por defecto, cada aviso y lo que cambió este cálculo siempre se muestran. Para el Usuario avanzado y el Administrador, una vez guardado el cálculo, la tabla de operaciones se abre sola cuando una razón medida espera aprobación, con el botón que la aprueba.

El ejemplo resuelto de abajo es una playera genérica con cuatro operaciones, con los ajustes por defecto (15% de desperdicio en cada hilo, conos de 5,000 m, hilo de aguja tex 27, hilo de looper tex 18). Se muestra en metros y gramos, las unidades en las que corre el cálculo. La respuesta pesa el largo por prenda de cada hilo con su tex, los gramos de 1,000 m de hilo: gramos = ((metros × tex) ÷ (1,000)), y libras = ((gramos) ÷ (453.59237)).

```example
Cantidad de la orden: 1200
Operación: Unión de hombro; 514; 12 cm × 2; 12 SPI; 1 mm
Operación: Costura lateral; 514; 50 cm × 2; 12 SPI; 1 mm
Operación: Dobladillo inferior; 602; 100 cm × 1; 12 SPI; 1 mm
Operación: Pegar etiqueta; 301; 8 cm × 1; 12 SPI; 1 mm
Esperado neto por prenda: 44.1743 m
Esperado por prenda con desperdicio: 50.8005 m
Esperado peso por prenda: 0.997 g
Esperado peso de aguja por prenda: 0.249 g
Esperado peso de looper por prenda: 0.748 g
Esperado hilo de aguja por prenda: 9.2210 m
Esperado hilo de looper por prenda: 41.5795 m
Esperado hilo de aguja por orden: 11065.22 m
Esperado hilo de looper por orden: 49895.38 m
Esperado conos de aguja a comprar: 3
Esperado conos de looper a comprar: 10
```

## Pegar filas de una hoja de cálculo

Copie filas de una hoja de cálculo (una fila por línea, celdas separadas por tabuladores) y péguelas en el campo **Nombre**, **Clase de puntada**, **Largo de costura**, **Veces por prenda**, **Densidad de puntada** o **Grosor del material** de una fila de costura en **Calcular**; lo que se pega en cualquier otro campo no se lee como filas. Sin encabezado, las celdas llenan esa fila y las de abajo, desde el campo donde pegó, en este orden: nombre, clase, largo, veces, densidad, grosor. Una primera fila que nombra dos columnas o más (como Nombre, Clase, Largo) se lee como encabezado, y las columnas se asignan por su nombre; una columna que el encabezado no nombra se deja fuera. Se agregan filas cuando hace falta; una línea pegada que cae en una fila de evento se deja fuera, y también las celdas después de la última columna. Una marca de pulgadas o yardas después de un número (in, inch, yd, yard o ") se quita, y también pcs, pieces, min y %, y el número va en la unidad de la propia fila; cualquier otra unidad, como cm, mm, SPI o st/cm, se marca como texto que no es un número; 2,5 se lee como 2.5. Un valor que no se puede leer nunca se adivina: no se escribe, y una línea bajo su campo dice por qué: una clase que no está en la lista, un texto que no es un número, o un número como 8,749 que puede ser miles o un decimal (escríbalo con punto). La nota dice cuántas filas se pegaron y cuántos valores hay que revisar, con Deshacer. Enter en el largo de costura de la última fila agrega una costura.

## La guía paso a paso

En **Calcular**, el interruptor **Guía paso a paso** (**Guía** en un teléfono), Encendida o Apagada, muestra una sugerencia sobre las filas: en la muestra, cambiar cualquier valor o empezar su propia orden; luego qué fila aún necesita su largo de costura, con ese campo marcado; luego corregir el problema bajo las filas; luego presionar **Guardar**; ya guardado, que las exportaciones están bajo la respuesta. Está encendida para un usuario nuevo, y la página guarda su elección en este dispositivo.

## Deshacer

Después de un paso que descarta trabajo, una nota al pie de la pantalla dice qué pasó y ofrece **Deshacer** durante 5 segundos: una fila o costura quitada, lo pegado, la orden borrada, la muestra cargada sobre una orden suya, y la orden de la revisión rápida abierta sobre la suya en **Calcular**. La nota se queda mientras el puntero o el foco estén en ella, y Escape la cierra. Una nota nueva reemplaza a la anterior. Salvo después de quitar una fila, su siguiente cambio cierra la nota, porque Deshacer descartaría ese cambio también.

## De dónde sale cada razón

Cada costura toma su razón de uno de tres métodos, elegido en **Razón desde**. **Calculada de la puntada**, la de por defecto, usa R = A + ((B × t) ÷ (s)), donde s es el largo de puntada según la densidad y t el grosor, con A y B por clase de puntada de la tabla del fabricante AMANN. En el sobrehilado y el recubrimiento solo una parte de B, T, sigue el grosor y el resto es el ancho de costura (se ve en **Lo que usa**): R = A + (((B − T) + (T × t)) ÷ (s)). T se mide en estudios publicados de estas puntadas, así que a 1 mm las dos formas coinciden; una clase que ningún estudio midió (406, 407, 512, 607) toma la división de la clase estudiada más cercana y se marca fuera de 1 mm. Una puntada de seguridad (515, 516) son sus dos puntadas cosidas lado a lado sin hilo compartido, así que su razón es la suma de ambas. **Tabla del fabricante de hilo** usa la razón de Coats para la clase, publicada a 7 puntadas por cm; a cualquier otra densidad el resultado se marca como base distinta. **Medida** usa una razón que usted midió, descrita en la sección siguiente. Una clase sin valor en la tabla elegida detiene el cálculo y nombra la clase y la tabla: nunca se toma prestado el valor de una clase vecina.

```example
Desperdicio: 10 %
Operación: Costura; 301; 100 in × 1; 10 SPI; 1 mm
Esperado razón: 2.6087
Esperado por prenda con desperdicio: 7.2886 m
```

```example
Desperdicio: 20 %
Operación: Costura; 504; 50 in × 1; 12 SPI; 2 mm
Esperado razón: 16.9042
Esperado por prenda con desperdicio: 25.7620 m
```

```example
Operación: Costura; 301; 10 in × 1; 10 SPI; 1 mm; tabla
Esperado neto por prenda: 0.694 yd
```

## Razones medidas

Cuando midió una costura, elija **Medida** en **Razón desde**, y luego cómo en **Medido por**: **Razón escrita** (la **Razón medida** misma), **Desenhebrando una muestra** (el **Largo de la muestra**, el **Hilo de aguja desenhebrado** y el **Hilo de looper desenhebrado**), **Pesando conos** (el **Largo de costura cosido**, los **Gramos usados del cono de aguja** y los **Gramos usados del cono de looper**), o **Medición aprobada** (una de la biblioteca, por su nombre). Un valor medido pertenece solo a ese cálculo, y el resultado lo marca hasta que el Usuario avanzado o el Administrador lo aprueba en la biblioteca con **Aprobar esta razón en la biblioteca**, en el resultado guardado; la nota "Aprobada. Versión de ajustes N." lo confirma, y después cualquiera puede elegirlo por su nombre. Una razón que ya está en la biblioteca (la misma clase, razón, reparto y método) se rechaza con "Esta razón medida ya está en la biblioteca como" y el nombre que tiene ahí. Una razón obtenida pesando conos ya incluye el desperdicio, así que no se le suma ningún %, y su nota dice "pesando". Las razones desenhebradas o escritas sí llevan el % de desperdicio del hilo.

En el ejemplo, de una muestra de 15 cm de una costura 401 salieron 19.5 cm de hilo de aguja y 62 cm de hilo de looper.

```example
Operación: Costura; 401; 100 cm × 1; 12 SPI; 1 mm; desenhebrado 15 cm: aguja 19.5 cm, looper 62 cm
Esperado neto por prenda: 5.43333 m
Esperado hilo de aguja por prenda: 1.495 m
Esperado por prenda con desperdicio: 6.24833 m
```

## Botones, presillas y otros eventos

Las operaciones por conteo, como botones, ojales y presillas, se cuentan en el producto, como en el muestrario. Presione **Agregar un evento**, elija el **Evento** de la biblioteca de eventos, escriba cuántos hay en una prenda en **Veces por prenda**, y elija su **Hilo de aguja** y su **Hilo de bobina**. Cada evento lleva un largo de hilo y su reparto entre hilo de aguja y de bobina. Todo valor inicial es una estimación y se marca como tal hasta que alguien lo verifica con una prueba de desenhebrado o una cifra del fabricante y el Usuario avanzado o el Administrador actualiza la biblioteca. Seis presillas de pasador a 0.48 m cada una, mitad y mitad:

```example
Evento: belt_loop_bartack × 6
Esperado neto por prenda: 2.88 m
Esperado hilo de aguja por prenda: 1.656 m
Esperado por prenda con desperdicio: 3.312 m
```

## Marcas, fuentes y el rastro

Junto a cada valor el resultado muestra su fuente: Por defecto, Ingresado, Datos publicados (con el nombre de la tabla), Medido, Asignado a la clase más cercana, Derivado o Estimado. Aparece una marca cuando una densidad o un grosor quedan fuera del rango para el que se calibró la fórmula (4 a 6 puntadas por cm, y 1 mm, o 0.0394 in), cuando un valor de tabla se usa a otra densidad, cuando un valor se asigna a la clase más cercana, es derivado o estimado, y para un valor medido aún sin aprobar. Las marcas se listan por fila en **Advertencias** del resultado y en cada exportación. Abra **Valores usados y el rastro** de una operación, en la tabla de operaciones, para seguir sus números paso a paso, del largo de puntada al hilo neto.

## El cálculo detrás de cada número

Cada resultado se escribe como fórmulas con nombre, en el orden en que el cálculo las resuelve: el largo de puntada, la razón y el hilo de cada fila, luego cada hilo por prenda y por orden, su peso y sus conos, luego todos los hilos juntos, y el costo para el Usuario avanzado y el Administrador. Cada grupo va entre paréntesis, así que nunca hay que recordar qué operación va primero, y bajo cada fórmula la misma fórmula lleva los números de este cálculo, para revisarla con una calculadora. Cada línea parte de los números tal como se muestran, así que la cadena se puede rehacer a mano. Presione **Ver el cálculo** en la respuesta para ir ahí. La exportación XLSX lleva las mismas fórmulas como fórmulas vivas de la hoja.

## Unidades

Los resultados se muestran en yardas y libras por defecto, y en metros y gramos con el interruptor **m · g** de la barra superior. El grosor se escribe en pulgadas por defecto, con cuatro decimales (1 mm es 0.0394 in), y en mm con el interruptor; los selectores de unidad de cada fila pueden tomar otra unidad para esa fila. Por dentro el cálculo corre en metros y milímetros y nunca redondea en el camino: solo se redondea lo que ve. Una marca compara un valor con su límite en la unidad en que lo escribió, así que el 0.0394 in por defecto no se marca y 0.04 in sí.

## Resultados guardados y exportaciones

Un cálculo solo se guarda cuando presiona **Guardar** en **Calcular**, tal cual, con sus entradas, sus resultados, la versión de ajustes que usó, los cambios solo para ese cálculo, quién lo hizo y cuándo, y la lista de ajustes distintos de los valores por defecto. Un resultado guardado nunca se edita: guardar de nuevo crea uno nuevo. **Resultados guardados** lista cada resultado guardado, lo haya guardado quien lo haya guardado, con su número, **Orden**, **Cantidad**, **Por**, **Cuándo** y versión de **Ajustes** (en un teléfono, Por, Cuándo y Ajustes se ven al abrir el resultado), los 50 más recientes primero; **Mostrar resultados anteriores** agrega los 50 siguientes. Hasta el primer guardado dice que no hay ninguno. **Abrir** muestra el resultado como lo muestra **Calcular**, con una línea que da su número, nombre, versión de ajustes, quién lo guardó y cuándo, leído otra vez en el idioma y las unidades de la página. Los ajustes y los resultados se quedan en el archivo de base de datos de la app, donde corre la app, y la app no los envía a ningún otro lugar. En la demostración pública, lo que escribe va al servidor de la demostración, se guarda solo hasta que ese servidor se duerma, se reinicie o se vuelva a desplegar (en el alojamiento gratuito de la demostración, que entonces pierde su disco), y no se muestra a otros visitantes: **Resultados guardados** lista solo los suyos, la demostración guarda hasta sus últimos 50 cálculos, y los ajustes cambian solo para su propio cálculo.

Las exportaciones de un resultado guardado están en **Exportar el resultado N**, en **Calcular** justo después de **Guardar**, y en un resultado guardado abierto: el reporte PDF, el libro XLSX y CSV para personas, y el archivo JSON de entrega para otras apps. El PDF, el XLSX y el CSV siguen el idioma y las unidades de la página, y sus horas se leen en la zona horaria de su dispositivo; el archivo de entrega nunca se traduce, y da el largo y el peso por prenda de cada hilo en las unidades del interruptor. El PDF abre con una portada que nombra el producto al que pertenecen los números (el **Producto o estilo** y la **Descripción** que escribió, ambos opcionales; si se dejan vacíos, la portada dice que la orden no nombra producto, y lo mismo dicen la respuesta, el CSV y el resumen del XLSX) y responde cada pregunta en una línea (hilo por prenda en peso, conos a comprar, y el costo para el Usuario avanzado y el Administrador), cada una con liga a una sección que se sostiene sola (la pregunta, las condiciones con los valores por defecto marcados, la respuesta y una gráfica), y con la lista de materiales: el color, el calibre y el hilo por prenda en peso y en largo de cada artículo de hilo. El cálculo detrás de cada número sigue a las secciones, y luego las tablas completas en el orden de la pantalla: hilo por artículo, las operaciones, las advertencias y lo que cambió este cálculo; el CSV sigue el mismo orden. El XLSX tiene las mismas secciones y la lista de materiales, con el cálculo como fórmulas vivas en la hoja de cada sección. Las exportaciones son copias del resultado guardado. Las de los usuarios de todos los días no llevan tarifas ni costos, y el archivo de entrega nunca lleva uno, lo exporte quien lo exporte.

## Ajustes y quién puede cambiarlos

**Ajustes** guarda los valores por defecto, el rango de calibración, las tablas de coeficientes, repartos y razones, los factores de puntadas de seguridad, el mapeo de máquinas especiales, la biblioteca de eventos, la biblioteca de mediciones y el catálogo de hilos (tex, color, largo de cono, % de desperdicio y precio de cono por hilo). Su primera línea nombra la versión de ajustes en uso. El Lector y el Creador ven todos los ajustes salvo los precios, solo para leer, y la línea dice que solo el Usuario avanzado y el Administrador pueden cambiarlos. Cada cambio guardado crea una nueva versión de ajustes con quién y cuándo, listada en **Versiones de ajustes** con su nota, para que todos la lean. El Usuario avanzado y el Administrador también pueden cambiar cualquier ajuste para un solo cálculo, en **Calcular**; el resultado lo marca y los ajustes guardados quedan como estaban.

## Cuentas e inicio de sesión

La app corre en uno de dos modos (no en la demostración pública, que no pide inicio de sesión y hace de cada visitante un Usuario avanzado). Solo, el de por defecto, no pide inicio de sesión: la única persona que la usa es Administrador. El modo equipo pide inicio de sesión y tiene cuatro roles: el Lector ve resultados, el Creador además escribe entradas y calcula, el Usuario avanzado además cambia ajustes, tarifas y costos, y el Administrador además administra cuentas. El primer Administrador se crea en la línea de comandos (ver el README); hasta entonces, la página de inicio de sesión lo dice.

Para iniciar sesión, escriba su **Usuario** y su **Contraseña** y presione **Iniciar sesión**. Un usuario o una contraseña equivocados dicen "El usuario o la contraseña no son correctos." Después de 5 intentos fallidos con un mismo usuario desde una misma computadora en 15 minutos, o de 20 intentos fallidos desde una misma computadora con cualquier usuario, la página dice "Demasiados intentos. Espere 15 minutos e inténtelo de nuevo." En el segundo caso esa computadora espera para todos los usuarios. Una sesión dura 12 horas, y **Cerrar sesión** la termina en el acto.

En **Cuentas**, el Administrador ve el **Usuario**, el **Rol**, la casilla **Activa** y un campo **Contraseña nueva** con **Poner** de cada cuenta. Cambiar el rol o marcar la casilla se guarda en el acto; **Poner** guarda la contraseña nueva. **Agregar cuenta** crea una con un **Usuario** (de 1 a 80 caracteres, que no exista ya; la página quita los espacios de los extremos), una **Contraseña** y un **Rol**, que empieza en Creador. Cada cambio responde "Se agregó nombre." o "Se cambió nombre.", o dice por qué se rechazó. Una contraseña necesita al menos 10 caracteres. Un cambio de rol, contraseña o estado cierra la sesión de esa persona. Una cuenta nunca se borra, solo se desactiva, y el último Administrador activo no se puede desactivar ni cambiar a otro rol.

## Para el Usuario avanzado y el Administrador

Esta parte de la guía solo se muestra al Usuario avanzado y al Administrador. Los usuarios de todos los días escriben las entradas mínimas, un largo de costura por fila, y calculan con los valores por defecto que usted pone; usted decide cuáles son. En **Ajustes** puede cambiar cada valor que usa la calculadora: los **Valores por defecto** (clase de puntada, densidad de puntada, grosor del material, razón desde, tabla de razones, veces por prenda, cantidad de la orden, y el % de desperdicio y el largo de cono con que empieza un hilo nuevo), el rango de calibración, las tablas de coeficientes, repartos y razones, los factores de puntadas de seguridad, las máquinas especiales, la biblioteca de eventos, las mediciones aprobadas y el catálogo de hilos con su % de desperdicio, largo de cono y precio de cono. Un valor que cambia deja de ser un valor por defecto, y cada resultado que lo usa lo lista entre los ajustes distintos de los valores por defecto.

El formulario edita los **Valores por defecto**, el **Catálogo de hilos** (el código, nombre, tex, color, % de desperdicio, largo de cono y precio de cono de cada hilo; **Agregar un artículo** agrega uno, que empieza con tex 27 y el % de desperdicio y el largo de cono por defecto, y **Quitar** saca uno) y, en la **Biblioteca de eventos**, el hilo por evento y el % de aguja y de bobina de cada evento. Las **Mediciones aprobadas** se listan tal cual. Todo lo demás (las tablas, el rango de calibración, los factores de puntadas de seguridad, las máquinas especiales, agregar o quitar un evento o una medición aprobada) se edita en **Todos los ajustes en JSON**: cambie el texto, presione **Aplicar JSON** para pasarlo al formulario, y luego guarde. Un texto que no es JSON válido se rechaza con "No se pudo leer el JSON:" y el motivo, y el formulario queda como estaba. Escriba una nota corta en **Qué cambió** y presione **Guardar ajustes**; si la deja vacía, la nota dice "Ajustes cambiados". Antes de guardar, la app revisa cada valor y lista lo que rechaza, como un reparto que no suma 100%, y no guarda nada hasta que se corrige. Si alguien guardó una versión más nueva mientras tanto, no guarda nada y le pide volver a cargar y hacer el cambio otra vez.

Cada cambio guardado crea una nueva versión de ajustes con su nombre, la hora y su nota. Las notas se guardan con cada versión y cualquiera puede leerlas en **Versiones de ajustes**; no se muestran en las pantallas principales. Para probar un valor sin cambiar los ajustes, use **Cambios solo para este cálculo** en **Calcular**: **Agregar un cambio**, elija el **Ajuste** por su nombre, y para un artículo de hilo o un evento luego **Qué valor** (un valor que la lista no tiene, como una entrada de tabla, por su **Ruta del ajuste** en **Otro ajuste, por su ruta**), y escriba el **Valor para este cálculo**; la X quita un cambio. El resultado lo marca y los ajustes guardados quedan como estaban. Una razón medida en un cálculo se puede aprobar en la biblioteca desde el resultado guardado de ese cálculo, y desde entonces cualquiera puede elegirla por su nombre.

Los precios de cono y el costo del hilo solo se muestran al Usuario avanzado y al Administrador, en pantalla y en las exportaciones; el archivo JSON de entrega nunca los lleva, lo exporte quien lo exporte. Los precios de la semilla son marcadores redondos: cámbielos por los suyos.
