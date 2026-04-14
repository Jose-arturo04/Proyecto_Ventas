import pandas as pd
from sqlalchemy import create_engine, text
import os

# --- CONFIGURACIÓN ---
SERVER = '(localdb)\\MSSQLLocalDB' 
DATABASE = 'Proyecto_Analisis_Venta'
DATA_FOLDER = 'data'
conn_str = f"mssql+pyodbc://@{SERVER}/{DATABASE}?driver=ODBC+Driver+17+for+SQL+Server&Trusted_Connection=yes"

try:
    engine = create_engine(conn_str)
    print(f">>> Conectando a: {SERVER}...")
except Exception as e:
    print(f"Error de conexión: {e}")

def run_pipeline():
    if not os.path.exists(DATA_FOLDER):
        print(f"❌ Error: No se encontró la carpeta '{DATA_FOLDER}'")
        return

    try:
        # 1. Extracción
        print("1. Leyendo archivos CSV...")
        df_cust = pd.read_csv(os.path.join(DATA_FOLDER, 'customers.csv'))
        df_prod = pd.read_csv(os.path.join(DATA_FOLDER, 'products.csv'))
        df_ord = pd.read_csv(os.path.join(DATA_FOLDER, 'orders.csv'))

        print("2. Transformando datos para el esquema DWH...")
        
        # --- MAPEO DIM_CUSTOMER ---
        df_cust['CustomerName'] = df_cust['FirstName'].fillna('') + ' ' + df_cust['LastName'].fillna('')
        df_cust['SourceSystem'] = 'CSV_Python_ETL'
        df_cust = df_cust.rename(columns={'CustomerID': 'CustomerID_Source'})
        df_dim_customer = df_cust[['CustomerID_Source', 'CustomerName', 'City', 'SourceSystem']].drop_duplicates()

        # --- MAPEO DIM_PRODUCT ---
        df_prod['SourceSystem'] = 'CSV_Python_ETL'
        df_prod = df_prod.rename(columns={'ProductID': 'ProductID_Source'})
        df_dim_product = df_prod[['ProductID_Source', 'ProductName', 'Category', 'SourceSystem']].drop_duplicates()

        # --- MAPEO DIM_TIME ---
        fechas = pd.to_datetime(df_ord['OrderDate']).unique()
        df_time = pd.DataFrame(fechas, columns=['FullDate'])
        df_time['TimeKey'] = df_time['FullDate'].dt.strftime('%Y%m%d').astype(int)
        df_time['Year'] = df_time['FullDate'].dt.year
        df_time['Quarter'] = df_time['FullDate'].dt.quarter
        df_time['Month'] = df_time['FullDate'].dt.month
        df_time['MonthName'] = df_time['FullDate'].dt.month_name()
        df_time['DayOfWeek'] = df_time['FullDate'].dt.day_name()
        df_dim_time = df_time.drop_duplicates()

        # 3. Carga
        print("3. Subiendo a SQL Server (Limpieza Jerárquica y Carga)...")
        
        # LIMPIEZA EN ORDEN JERÁRQUICO
        with engine.begin() as connection:
            # 1ro: Borramos la tabla de Hechos (la que tiene las FK)
            connection.execute(text("DELETE FROM Fact_Sales"))
            # 2do: Borramos las Dimensiones (ya no tienen dependencias)
            connection.execute(text("DELETE FROM Dim_Time"))
            connection.execute(text("DELETE FROM Dim_Product"))
            connection.execute(text("DELETE FROM Dim_Customer"))
            print("   ✓ Integridad referencial respetada: Tablas limpias.")

        # Carga de datos
        df_dim_customer.to_sql('Dim_Customer', engine, if_exists='append', index=False)
        print("   ✓ Dim_Customer cargada.")
        
        df_dim_product.to_sql('Dim_Product', engine, if_exists='append', index=False)
        print("   ✓ Dim_Product cargada.")
        
        df_dim_time.to_sql('Dim_Time', engine, if_exists='append', index=False)
        print("   ✓ Dim_Time cargada.")

        print("\n>>> ¡CARGA DE DIMENSIONES FINALIZADA CON ÉXITO!")

    except Exception as e:
        print(f"\n❌ ERROR FINAL: {e}")

if __name__ == "__main__":
    run_pipeline()