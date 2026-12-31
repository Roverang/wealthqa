import { request, useApi, type Client, type Portfolio } from "../api";
import { Badge, Card, Form, Notice, Table, useAction } from "../ui";

export default function Clients() {
  const clients = useApi<Client[]>("/clients");
  const action = useAction();

  const kyc = (c: Client) => action.run(async () => {
    const result = await request<Client>(`/clients/${c.id}/kyc`, {});
    clients.reload();
    return `${result.client_code} KYC ${result.kyc_status}${result.kyc_reason ? `: ${result.kyc_reason}` : ""}`;
  });
  const open = (c: Client) => action.run(async () => {
    const p = await request<Portfolio>("/portfolios", { client_id: c.id, name: `${c.full_name.split(" ")[0]} Core` });
    return `Opened portfolio ${p.code} for ${c.full_name}`;
  });

  return (
    <>
      <Card title="Onboard a client (synthetic data only)">
        <Form title="New client" submit="Create client"
              fields={[
                { name: "full_name", label: "Full name" },
                { name: "email", label: "Email", type: "email" },
                { name: "date_of_birth", label: "Date of birth", type: "date" },
                { name: "country", label: "Country (ISO-2)", value: "GB" },
                { name: "risk_profile", label: "Risk profile", value: "BALANCED",
                  options: ["CONSERVATIVE", "BALANCED", "GROWTH"].map((v) => [v, v]) },
                { name: "id_document_ref", label: "ID reference (SYN-########)", value: "SYN-12345678" },
              ]}
              onSubmit={async (values) => {
                const c = await request<Client>("/clients", values);
                clients.reload();
                return `Created ${c.client_code}; KYC pending`;
              }} />
      </Card>
      <Card title="Clients">
        <Notice error={clients.error ?? action.error} message={action.message} />
        <Table head={["Code", "Name", "Country", "Risk", "KYC", "Action"]}
               rows={(clients.data ?? []).map((c) => ({
                 key: c.id,
                 cells: [c.client_code, c.full_name, c.country, c.risk_profile,
                   <span title={c.kyc_reason ?? undefined}><Badge value={c.kyc_status} /></span>,
                   c.kyc_status === "PENDING" ? <button onClick={() => kyc(c)}>Run KYC</button>
                     : c.kyc_status === "VERIFIED" ? <button className="quiet" onClick={() => open(c)}>Open portfolio</button>
                     : c.kyc_reason],
               }))} />
      </Card>
    </>
  );
}
