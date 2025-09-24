import boto3
import csv

# ==================== CONFIGURACIÓN ====================

accounts = [
    {"Name": "xpearqrhdv", "Id": "453134533604"},
    {"Name": "xpearqrhqa", "Id": "011685369400"},
    {"Name": "xpearqrhprd", "Id": "356748032872"}
]

role_name = "CrossAccountAccessFromAdmin"

tag_keys = [
    "Unidad de negocio",
    "Unidad Negocio",
    "Unidad de Negocio",
    "Proyecto",
    "Nombre del Proyecto",
    "Nombre de Proyecto"
]

output_file = "recursos_etiquetados_multicuenta.csv"
resultados = []

# ==================== FUNCIONES ====================

def assume_role(account_id, role_name):
    sts = boto3.client('sts')
    role_arn = f"arn:aws:iam::{account_id}:role/{role_name}"
    response = sts.assume_role(
        RoleArn=role_arn,
        RoleSessionName="TagAuditSession"
    )
    credentials = response['Credentials']
    return credentials

def parse_arn(arn):
    parts = arn.split(":")
    service = parts[2] if len(parts) > 2 else "Unknown"
    account_id = parts[4] if len(parts) > 4 else "Unknown"
    return service, account_id

# ==================== EJECUCIÓN ====================

for account in accounts:
    print(f"\n🔄 Procesando cuenta: {account['Name']} ({account['Id']})")

    try:
        creds = assume_role(account["Id"], role_name)

        session = boto3.Session(
            aws_access_key_id=creds["AccessKeyId"],
            aws_secret_access_key=creds["SecretAccessKey"],
            aws_session_token=creds["SessionToken"]
        )

        client = session.client('resourcegroupstaggingapi')

        seen_arns = set()

        for tag_key in tag_keys:
            print(f"🔍  Buscando recursos con etiqueta: {tag_key}")

            paginator = client.get_paginator('get_resources')
            page_iterator = paginator.paginate(
                TagFilters=[{"Key": tag_key}],
                ResourcesPerPage=50
            )

            for page in page_iterator:
                for resource in page.get("ResourceTagMappingList", []):
                    arn = resource.get("ResourceARN", "")
                    if arn in seen_arns:
                        continue
                    seen_arns.add(arn)

                    resource_type, account_id = parse_arn(arn)
                    tags = {t["Key"]: t["Value"] for t in resource.get("Tags", [])}
                    tag_string = "; ".join([f"{k}={v}" for k, v in tags.items()])

                    row = {
                        "Cuenta": account["Name"],
                        "AccountId": account_id,
                        "ResourceARN": arn,
                        "ResourceType": resource_type,
                        "Tags": tag_string
                    }

                    # Añadir columnas individuales por clave
                    for key in tag_keys:
                        row[key] = tags.get(key, "")

                    resultados.append(row)

    except Exception as e:
        print(f"❌ ERROR en cuenta {account['Name']}: {str(e)}")
        continue

# ==================== EXPORTACIÓN ====================

fieldnames = ["Cuenta", "AccountId", "ResourceARN", "ResourceType", "Tags"] + tag_keys

with open(output_file, mode='w', newline='', encoding='utf-8') as f:
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    writer.writeheader()
    for row in resultados:
        writer.writerow(row)

print(f"\n✅ Exportado a: {output_file}")
print(f"🧮 Total de recursos encontrados: {len(resultados)}")
