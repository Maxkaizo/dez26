# Bitácora: habilitar Spark en el entorno local (WSL2)

**Fecha:** 2026-11-26
**Entorno:** WSL2 (Ubuntu 24.04) · Python 3.12 · uv · OpenJDK 21.0.13

## Objetivo

Dejar funcionando y validadas dos formas de usar Spark en local:

1. **PySpark puro:** el paquete `pyspark` instalado con uv, que trae sus propios JARs y arranca la JVM bajo demanda.
2. **Binario completo de Spark:** `spark-submit`, `spark-shell`, `pyspark` y el modo cluster standalone (master + worker).

---

## 1. Síntoma

Después de crear el proyecto e instalar pyspark:

```bash
cd ~/dez26/05_batch
uv init
uv add pyspark
uv run python -c "import pyspark; print(pyspark.__version__)"   # → 4.3.0
```

El script de prueba `test_spark.py` falló al crear la `SparkSession`:

```
FileNotFoundError: [Errno 2] No such file or directory:
'/home/maxkaizo/spark/spark-3.5.5-bin-hadoop3/./bin/spark-submit'
```

## 2. Diagnóstico

| Pregunta | Comando | Hallazgo |
|---|---|---|
| ¿De dónde sale esa ruta? | `grep -rn "SPARK_HOME" ~/.bashrc ~/.profile ~/.bash_profile` | `~/.bashrc`, líneas 141-145 |
| ¿Qué hay en ese bloque? | `sed -n '135,150p' ~/.bashrc` | `JAVA_HOME`, `SPARK_HOME`, `PATH` y dos `PYTHONPATH` |
| ¿Java funciona? | `ls /usr/lib/jvm/`, `java -version`, `echo $JAVA_HOME` | Sí: OpenJDK 21 instalado y bien configurado |
| ¿Existe la instalación de Spark? | `ls -la ~/spark/` | **No**: la carpeta `~/spark` no existía |

Bloque original de `~/.bashrc`:

```bash
export JAVA_HOME="/usr/lib/jvm/java-21-openjdk-amd64"
export PATH="${JAVA_HOME}/bin:${PATH}"

export SPARK_HOME="${HOME}/spark/spark-3.5.5-bin-hadoop3"                          # línea 141
export PATH="${SPARK_HOME}/bin:${PATH}"                                             # línea 142

export PYTHONPATH="${SPARK_HOME}/python/:$PYTHONPATH"                               # línea 144
export PYTHONPATH="${SPARK_HOME}/python/lib/py4j-0.10.9.7-src.zip:$PYTHONPATH"      # línea 145
```

## 3. Causa raíz

Quedaron restos de una instalación anterior de Spark 3.5.5 que ya se había borrado:

1. **`SPARK_HOME` apuntaba a una carpeta inexistente.** Cuando `SPARK_HOME` está definido, PySpark no usa los JARs de su paquete y lanza el `spark-submit` de esa ruta, que no existía.
2. **Las versiones no coincidían.** El pyspark del venv es 4.3.0 y `SPARK_HOME` apuntaba a 3.5.5. Aunque la carpeta hubiera existido, mezclar versiones habría causado errores.
3. **`PYTHONPATH` era un riesgo latente.** Tiene prioridad sobre el venv, así que habría tapado el pyspark gestionado por uv. Además es global (afecta a todos los proyectos) y fijaba una versión concreta de py4j (`0.10.9.7`, la de Spark 3.5).

## 4. Correcciones aplicadas

### 4.1 Respaldo
```bash
cp ~/.bashrc ~/.bashrc.bak
```

### 4.2 Desactivar la configuración vieja (opción 1)
Se comentaron las líneas de Spark y `PYTHONPATH`. La 143 está vacía.
```bash
sed -i '141,142s/^/# /; 144,145s/^/# /' ~/.bashrc
```
`JAVA_HOME` se conservó porque era correcto.

### 4.3 Instalar el binario de Spark 4.3.0 (opción 2)
Se usó la misma versión que el pyspark del venv.
```bash
mkdir -p ~/spark && cd ~/spark
curl -sI https://dlcdn.apache.org/spark/spark-4.3.0/spark-4.3.0-bin-hadoop3.tgz | head -n 1   # → 200
wget https://dlcdn.apache.org/spark/spark-4.3.0/spark-4.3.0-bin-hadoop3.tgz
wget https://downloads.apache.org/spark/spark-4.3.0/spark-4.3.0-bin-hadoop3.tgz.sha512
sha512sum -c spark-4.3.0-bin-hadoop3.tgz.sha512                                              # → OK
tar xzf spark-4.3.0-bin-hadoop3.tgz
ln -sfn ~/spark/spark-4.3.0-bin-hadoop3 ~/spark/current
```

### 4.4 Nueva configuración en `~/.bashrc`
Se agregó después de la línea 145, apuntando al symlink `current` y **sin `PYTHONPATH`**:
```bash
export SPARK_HOME="${HOME}/spark/current"
export PATH="${SPARK_HOME}/bin:${SPARK_HOME}/sbin:${PATH}"
```

**Por qué ya no se usa `PYTHONPATH`:** pyspark ahora viene del venv que gestiona uv. `SPARK_HOME` solo le indica a ese pyspark qué motor usar (JARs, `spark-submit`, `conf/`). El reparto queda así: la parte de Python la pone uv y el motor lo pone `~/spark/current`.

## 5. Validaciones

| # | Prueba | Resultado |
|---|---|---|
| 1 | Variables limpias en una terminal nueva (antes de 4.3) | `SPARK_HOME` y `PYTHONPATH` vacíos, `JAVA_HOME` correcto ✅ |
| 2 | `pyspark.__file__` | Dentro de `~/dez26/.venv/...` ✅ |
| 3 | `uv run python test_spark.py` (modo `local[*]`, sin `SPARK_HOME`) | Tabla impresa y UI en `localhost:4040` ✅ |
| 4 | Variables después de 4.4 | `SPARK_HOME=~/spark/current` y `which spark-submit` correcto ✅ |
| 5 | `spark-submit .../pi.py 10` | `Pi is roughly 3.14...` ✅ |
| 6 | `uv run python test_spark.py` con `SPARK_HOME` definido | Funciona. En la UI, **Environment → Classpath Entries** muestra los JARs de `~/spark/current/jars/` ✅ |
| 7 | `spark-shell` → `spark.range(100).count()` | `100` ✅ |
| 8 | `pyspark` → `spark.range(100).count()` | `100` ✅ |
| 9 | `start-master.sh --webui-port 8081` | Master en `spark://max.localdomain:7077` ✅ |
| 10 | `start-worker.sh spark://max.localdomain:7077` | 1 worker `ALIVE` ✅ |
| 11 | `uv run python test_cluster.py` | `Count: 1000000`, la app aparece en `:8081` y hay un executor en `:4040` ✅ |
| 12 | `stop-worker.sh`, `stop-master.sh`, `jps` | Sin procesos de Spark ✅ |

## 6. Estado final

- **Java:** OpenJDK 21 en `/usr/lib/jvm/java-21-openjdk-amd64`. No hubo que tocarlo.
- **Spark:** `~/spark/spark-4.3.0-bin-hadoop3`, con el symlink `~/spark/current` apuntando a ella.
- **PySpark:** 4.3.0 en el venv de uv (`~/dez26/.venv`).
- **`~/.bashrc`:** el bloque viejo quedó comentado y el nuevo usa `SPARK_HOME=~/spark/current`, sin `PYTHONPATH`.
- **Respaldo:** `~/.bashrc.bak`, con el estado anterior a los cambios.

## 7. Lecciones

- Si `SPARK_HOME` está definido, **manda sobre los JARs del paquete pyspark**. Revisarlo es lo primero ante errores de `spark-submit` o `java_gateway`.
- **La versión del binario y la de pyspark deben coincidir siempre.**
- **No usar `PYTHONPATH` para pyspark** cuando se trabaja con uv o venvs.
- Apuntar `SPARK_HOME` a un **symlink** (`current`) permite cambiar de versión sin editar `.bashrc`.
- El venv quedó en `~/dez26/.venv` y no en `05_batch/.venv`, porque `uv init` registró `05_batch` como miembro del workspace de `~/dez26`.
