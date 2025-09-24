import boto3
import csv
from tqdm import tqdm

# ========= CONFIGURACIÓN =========
accounts = [
    {"Name": "xpearqrhdv", "Id": "453134533604"},
    {"Name": "xpearqrhqa", "Id": "011685369400"},
    {"Name": "xpearqrhprd", "Id": "356748032872"}
]
role_name = "CrossAccountAccessFromAdmin"
output_file = "reporte_recursos_arn_tags.csv"

# ========= FUNCIONES =========
def assume_role(account_id, role_name):
    sts = boto3.client("sts")
    response = sts.assume_role(
        RoleArn=f"arn:aws:iam::{account_id}:role/{role_name}",
        RoleSessionName="ARNTagScanSession"
    )
    return response["Credentials"]

def obtener_recursos_taggeables(session):
    client = session.client("resourcegroupstaggingapi")
    resources = []
    paginator = client.get_paginator("get_resources")
    page_iterator = paginator.paginate(ResourcesPerPage=50)

    for page in page_iterator:
        resources.extend(page["ResourceTagMappingList"])
    return resources

# ========= EJECUCIÓN =========
all_data = []
all_tag_keys = set()

print("🔍 Obteniendo recursos de todas las cuentas...")

for account in accounts:
    print(f"\n🔄 Procesando cuenta: {account['Name']} ({account['Id']})")
    try:
        creds = assume_role(account["Id"], role_name)
        session = boto3.Session(
            aws_access_key_id=creds["AccessKeyId"],
            aws_secret_access_key=creds["SecretAccessKey"],
            aws_session_token=creds["SessionToken"]
        )

        recursos = obtener_recursos_taggeables(session)

        for res in recursos:
            arn = res.get("ResourceARN", "")
            tags = {tag["Key"]: tag["Value"] for tag in res.get("Tags", [])}
            tipo = arn.split(":")[2] if ":" in arn else "desconocido"

            all_tag_keys.update(tags.keys())
            all_data.append({
                "Cuenta": account["Name"],
                "ARN": arn,
                "Tipo": tipo,
                **tags
            })

    except Exception as e:
        print(f"❌ ERROR en cuenta {account['Name']}: {str(e)}")

# ========= EXPORTAR CSV =========
tag_keys_sorted = sorted(all_tag_keys)
fieldnames = ["Cuenta", "ARN", "Tipo"] + tag_keys_sorted

with open(output_file, "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    writer.writeheader()

    for row in all_data:
        row_data = {key: row.get(key, "") for key in fieldnames}
        writer.writerow(row_data)

print(f"\n✅ Archivo generado: {output_file}")
print(f"📦 Recursos exportados: {len(all_data)}")
