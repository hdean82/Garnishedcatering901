-- Keep each receipt private to its team member and to that member's workspace.
ALTER POLICY garnished_read_receipts_owner ON public.garnished_client_message_reads
  USING (user_id = (SELECT auth.uid()) AND app_private.is_manager(garnished_client_message_reads.business_id))
  WITH CHECK (user_id = (SELECT auth.uid()) AND app_private.is_manager(garnished_client_message_reads.business_id));

-- Keep the menu catalog scoped to the row's actual workspace.
ALTER POLICY garnished_menu_read ON public.garnished_menu_items
  USING (app_private.is_manager(garnished_menu_items.business_id));
ALTER POLICY garnished_menu_insert ON public.garnished_menu_items
  WITH CHECK (app_private.is_manager(garnished_menu_items.business_id));
ALTER POLICY garnished_menu_update ON public.garnished_menu_items
  USING (app_private.is_manager(garnished_menu_items.business_id))
  WITH CHECK (app_private.is_manager(garnished_menu_items.business_id));
ALTER POLICY garnished_menu_delete ON public.garnished_menu_items
  USING (app_private.is_manager(garnished_menu_items.business_id));
