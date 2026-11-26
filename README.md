# Azure VNet Provisioning API

Simple FastAPI service to create Azure Virtual Networks with subnets and store/retrieve the provisioned details in Azure Table Storage.

## Prerequisites

- Python 3.11+
- An Azure subscription with:
  - A Resource Group
  - A Storage Account (Table Storage)
  - An Azure App Service (Linux, Python 3.11) with **System-assigned Managed Identity** enabled
- RBAC roles on the identity (Managed Identity in Azure, or your `az login` user locally):
  - `Network Contributor` on the target Resource Group
  - `Storage Table Data Contributor` on the Storage Account
- **App Service Authentication** configured with **Microsoft Entra ID** (allow all authenticated users in the tenant)

## Deploy to Azure App Service (Portal)

1. **Create the deployment zip** (from the repo root, containing `app/` and `requirements.txt`):
   ```powershell
   Compress-Archive -Path "app", "requirements.txt" -DestinationPath "api-for-azr-deploy.zip" -Force
   ```

2. **Set App Settings** in Azure Portal (**App Service → Environment variables**):
   - `AZURE_SUBSCRIPTION_ID`
   - `AZURE_RESOURCE_GROUP`
   - `AZURE_STORAGE_ACCOUNT`
   - `AZURE_TABLE_NAME` = `VNetRecords`
   - `SCM_DO_BUILD_DURING_DEPLOYMENT` = `true`
   - `ENABLE_ORYX_BUILD` = `true`

3. **Set Startup Command** (**App Service → Configuration → General settings**):
   ```text
   gunicorn -w 2 -k uvicorn.workers.UvicornWorker app.main:app
   ```

4. **Upload the zip** via **App Service → Deployment Center** (or **Advanced Tools / Kudu → Zip Push Deploy**).

5. **Enable Authentication** under **App Service → Settings → Authentication → Add identity provider → Microsoft** (Entra ID).

6. **Access the API** (Swagger UI) at:
   ```text
   https://<your-app-name>.azurewebsites.net/docs
   ```

## Endpoints

| Method | Path | Description |
|---|---|---|
| `POST` | `/vnets` | Starts VNet + subnet provisioning asynchronously (`202 Accepted`) |
| `GET` | `/vnets` | Lists all stored VNet records |
| `GET` | `/vnets/{vnet_name}` | Gets a VNet record by name (check `provisioning_state`) |

### Example Request (`POST /vnets`)

```json
{
  "vnet_name": "demo-vnet-01",
  "location": "centralindia",
  "address_prefix": "10.0.0.0/16",
  "subnets": [
    { "name": "web-subnet", "address_prefix": "10.0.1.0/24" },
    { "name": "app-subnet", "address_prefix": "10.0.2.0/24" }
  ]
}
```
