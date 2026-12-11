import Link from "next/link";

export default function HomePage() {
  return (
    <main className="mx-auto grid min-h-screen max-w-6xl items-center gap-12 px-6 py-16 md:grid-cols-2">
      <div>
        <p className="text-sm font-medium uppercase tracking-[0.16em] text-accent">India GST operations</p>
        <h1 className="mt-3 text-4xl font-semibold tracking-tight md:text-5xl">GST work, with the manual entry taken out.</h1>
        <p className="mt-4 max-w-xl text-lg text-muted">
          GST Autopilot is a workspace for businesses and CA firms: companies, GSTINs, and the people
          allowed to see them. Invoice reading, GSTR-2B matching, and return preparation follow once the
          books are in. Nothing here files a return on your behalf.
        </p>
        <div className="mt-8 flex gap-3">
          <Link href="/register" className="inline-flex h-11 items-center rounded-md bg-accent px-5 text-sm font-medium text-white">
            Create a workspace
          </Link>
          <Link href="/login" className="inline-flex h-11 items-center rounded-md border border-line bg-surface px-5 text-sm font-medium">
            Sign in
          </Link>
        </div>
      </div>
      <div className="rounded-2xl border border-line bg-surface p-6">
        <p className="text-sm font-medium">What you can do in this release</p>
        <ul className="mt-4 space-y-3 text-sm text-muted">
          <li>Open a company workspace or a CA firm that holds many clients.</li>
          <li>Check a GSTIN’s format and checksum. That check does not prove the registration is active.</li>
          <li>Invite accountants and reviewers, and assign firm staff to specific clients.</li>
          <li>Keep registration certificates and an audit log of master-data changes.</li>
        </ul>
      </div>
    </main>
  );
}
