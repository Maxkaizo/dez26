from pyspark.sql import SparkSession

spark = (
    SparkSession.builder
    .master("spark://max.localdomain:7077")
    .appName("test-cluster")
    .getOrCreate()
)

print("Spark version:", spark.version)
print("Master:", spark.sparkContext.master)

df = spark.range(1_000_000)
print("Count:", df.count())

input("Revisa http://localhost:8081 y http://localhost:4040 — Enter para salir...")
spark.stop()