import { ArrowLeft, Download, FileText } from "@bop/icons";
import { Badge } from "@bop/ui/components/badge";
import { Button } from "@bop/ui/components/button";
import { PageHeader } from "@bop/ui/components/page-header";
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { cache } from "react";

import { InvoiceDetailTabs } from "@/app/(platform)/invoices/[id]/invoice-detail-tabs";
import {
  INVOICE_STATUS_BADGE_VARIANTS,
  INVOICE_STATUS_LABELS,
  INVOICE_TYPE_LABELS,
  invoicePdfUrl,
  invoiceWorkbookUrl,
} from "@/config/invoices";
import type { Invoice } from "@/config/invoices";
import { ApiRequestError } from "@/lib/api/envelope";
import { getInvoice } from "@/lib/invoices";

const getInvoiceCached = cache(getInvoice);

export async function generateMetadata({
  params,
}: {
  params: Promise<{ id: string }>;
}): Promise<Metadata> {
  const { id } = await params;
  try {
    const invoice = await getInvoiceCached(id);
    return { title: `Invoice ${invoice.number}` };
  } catch {
    return { title: "Invoice" };
  }
}

export default async function InvoiceDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  let invoice: Invoice;
  try {
    invoice = await getInvoiceCached(id);
  } catch (error) {
    if (error instanceof ApiRequestError && error.status === 404) {
      notFound();
    }
    throw error;
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title={`Invoice ${invoice.number}`}
        description={`${INVOICE_TYPE_LABELS[invoice.invoice_type]} · ${invoice.consignee_name}`}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant={INVOICE_STATUS_BADGE_VARIANTS[invoice.status] || "secondary"}>
              {INVOICE_STATUS_LABELS[invoice.status] || invoice.status}
            </Badge>
            {invoice.pdf_url && (
              <Button asChild size="sm" variant="outline">
                <a href={invoicePdfUrl(invoice.id)} target="_blank" rel="noreferrer">
                  <FileText className="mr-1.5 size-3.5" aria-hidden />
                  PDF
                </a>
              </Button>
            )}
            {invoice.download_url && (
              <Button asChild size="sm" variant="outline">
                <a href={invoiceWorkbookUrl(invoice.id)}>
                  <Download className="mr-1.5 size-3.5" aria-hidden />
                  Workbook
                </a>
              </Button>
            )}
            <Button asChild size="sm" variant="ghost">
              <Link href="/invoices">
                <ArrowLeft className="mr-1.5 size-3.5" aria-hidden />
                All invoices
              </Link>
            </Button>
          </div>
        }
      />

      <InvoiceDetailTabs invoice={invoice} />
    </div>
  );
}
