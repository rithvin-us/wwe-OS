import { redirect } from "next/navigation";

/**
 * The shared check-in kiosk runs full screen at /checkin, outside the
 * operator's shell, so an employee at the kiosk can't reach payroll,
 * invoices or sign-out. This old in-shell address forwards there.
 */
export default function CheckInKioskRedirect() {
  redirect("/checkin");
}
