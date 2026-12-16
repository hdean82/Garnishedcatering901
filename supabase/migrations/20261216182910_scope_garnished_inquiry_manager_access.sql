-- Use the same tested workspace-manager predicate used by the rest of Garnished Studio.
ALTER POLICY garnished_inquiry_read ON public.garnished_inquiries
  USING (app_private.is_manager(garnished_inquiries.business_id));

ALTER POLICY garnished_inquiry_update ON public.garnished_inquiries
  USING (app_private.is_manager(garnished_inquiries.business_id))
  WITH CHECK (app_private.is_manager(garnished_inquiries.business_id));
