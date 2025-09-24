import boto3
import csv
from datetime import datetime
from dateutil.relativedelta import relativedelta

# === CONFIGURACIÓN DE CUENTAS Y SERVICIOS ===
ACCOUNT_INFO = {
    "xpearqrhdv": {"id": "453134533604", "role_arn": "arn:aws:iam::453134533604:role/CrossAccountAccessFromAdmin"},
    "xpearqrhqa": {"id": "011685369400", "role_arn": "arn:aws:iam::011685369400:role/CrossAccountAccessFromAdmin"},
    "xpearqrhprd": {"id": "356748032872", "role_arn": "arn:aws:iam::356748032872:role/CrossAccountAccessFromAdmin"},
}

# Puedes dejarlo vacío para traer todos los servicios
SERVICIOS_COMPATIBLES = []  # ["AmazonEC2", "AmazonRDS", "AWSLambda"]

# === FECHAS DEL REPORTE (último mes cerrado) ===
end_date = datetime.today().replace(day=1)
start_date = end_date - relativedelta(months=1)

start_str = start_date.strftime("%Y-%m-%d")
end_str = end_date.strftime("%Y-%m-%d")

print(f"📅 Obteniendo costos por recurso del {start_str} al {end_str}")

# === CLIENTE PARA ASSUME ROLE EN CADA CUENTA ===
def assume_role(account_id, role_arn):
    sts = boto3.client('sts')
    response = sts.assume_role(
        RoleArn=role_arn,
        RoleSessionName=f"cost-explorer-session-{account_id}"
    )
    creds = response['Credentials']
    return boto3.client(
        'ce',
        aws_access_key_id=creds['AccessKeyId'],
        aws_secret_access_key=creds['SecretAccessKey'],
        aws_session_token=creds['SessionToken'],
        region_name="us-east-1"
    )

# === CONSULTAR COSTOS POR RECURSO CON ARN ===
def obtener_costos_por_recurso(client, account_id, servicio_filtro=None):
    try:
        filtro = {
            'Dimensions': {
                'Key': 'LINKED_ACCOUNT',
                'Values': [account_id]
            }
        }

        if servicio_filtro:
            filtro = {
                'And': [
                    {'Dimensions': {'Key': 'LINKED_ACCOUNT', 'Values': [account_id]}},
                    {'Dimensions': {'Key': 'SERVICE', 'Values': [servicio_filtro]}}
                ]
            }

        response = client.get_cost_and_usage(
            TimePeriod={
                'Start': start_str,
                'End': end_str
            },
            Granularity='MONTHLY',
            Metrics=['UnblendedCost'],
            Filter=filtro,
            GroupBy=[
                {
                    'Type': 'DIMENSION',
                    'Key': 'RESOURCE_ID'
                }
            ]
        )
        resultados = []
        for group in response['ResultsByTime'][0]['Groups']:
            arn = group['Keys'][0]
            costo = float(group['Metrics']['UnblendedCost']['Amount'])
            resultados.append((arn, costo))
        return resultados
    except Exception as e:
        print(f"❌ Error al obtener costos: {e}")
        return []

# === PROCESO PRINCIPAL ===
resultados_finales = []

for nombre, info in ACCOUNT_INFO.items():
    print(f"🔄 Procesando cuenta {nombre} ({info['id']})...")
    client = assume_role(info["id"], info["role_arn"])

    if SERVICIOS_COMPATIBLES:
        for servicio in SERVICIOS_COMPATIBLES:
            print(f"  🧾 Servicio: {servicio}")
            resultados = obtener_costos_por_recurso(client, info["id"], servicio)
            for arn, costo in resultados:
                resultados_finales.append({
                    "Cuenta": nombre,
                    "Servicio": servicio,
                    "Recurso": arn,
                    "Costo USD": round(costo, 4)
                })
    else:
        resultados = obtener_costos_por_recurso(client, info["id"])
        for arn, costo in resultados:
            resultados_finales.append({
                "Cuenta": nombre,
                "Servicio": "Desconocido",  # No se puede saber directamente aquí
                "Recurso": arn,
                "Costo USD": round(costo, 4)
            })

# === EXPORTAR A CSV ===
with open("reporte_costos_con_arn.csv", mode="w", newline="", encoding="utf-8") as file:
    writer = csv.DictWriter(file, fieldnames=["Cuenta", "Servicio", "Recurso", "Costo USD"])
    writer.writeheader()
    for row in resultados_finales:
        writer.writerow(row)

print("✅ Reporte generado: reporte_costos_con_arn.csv")
