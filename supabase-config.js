/*
  Browser-safe Supabase settings. The publishable/anon key is intended for public clients;
  database access must be protected by the RLS policies in Supabase migrations.
  NEVER put the service_role/secret key in this file.
*/
window.GMPI_SUPABASE_CONFIG = Object.freeze({
  url: 'https://xgyigpfxpzvephfwktoc.supabase.co',
  publishableKey: 'sb_publishable_f8Mq6cYWXu2hSzTJfMxoWg_Zg0U-xv6' // Add the project publishable (anon) key here; never use service_role.
});
