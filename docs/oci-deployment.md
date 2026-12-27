# OCI Free-Tier Deployment Status

**Status as of 2026-12-26: not deployed.** The application remains on the Render demo in Oregon. Do not use that deployment with real claim documents.

## Region and free allowance

- OCI reports `ap-hyderabad-1` as the tenancy home region with subscription status `READY`.
- OCI Always Free A1 compute is limited to 1,500 OCPU-hours and 9,000 GB-hours per month, equivalent to up to 2 OCPUs and 12 GB memory. Combined Always Free boot and block volume storage is 200 GB in the home region.
- The account's larger A1 service-limit values are not the Always Free allowance.
- Official resource details: [OCI Always Free resources](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm).

## Provisioning attempt

The account was confirmed fresh, with no existing compute instances. A Hyderabad VCN, internet gateway, route, and public subnet were created. The default security list allows SSH; the application port was not opened. No instance received a public IP.

OCI rejected `VM.Standard.A1.Flex` launches in Hyderabad's only availability domain:

| Shape | Result |
|---|---|
| 2 OCPUs, 12 GB RAM, 50 GB boot volume | `Out of host capacity` |
| 1 OCPU, 6 GB RAM, 50 GB boot volume | `Out of host capacity` |

No VM, boot volume, or application was created. The VCN resources are ready for a future retry. OCI documents out-of-host capacity as temporary and recommends trying another availability domain or waiting; Hyderabad has only one availability domain. Launching in another region would not use this tenancy's home-region Always Free allowance.

## Next step

Retry the A1 launch in Hyderabad when capacity becomes available. The 1 OCPU / 6 GB option is the current target; the full FastAPI, Celery worker, Postgres, Redis, and OCR stack needs validation on the resulting ARM64 VM. Keep application access restricted to SSH tunneling until TLS and user authentication are configured. Do not use the Oregon Render service for real claim data.
