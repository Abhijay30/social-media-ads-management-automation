UPDATE ai_configs
SET settings = jsonb_set(
    jsonb_set(settings, '{image_mode}', '"comfyui"'),
    '{steps}', to_jsonb(CASE WHEN settings->>'steps' = '24' THEN 18 ELSE COALESCE((settings->>'steps')::int, 18) END)
)
WHERE settings->>'image_mode' = 'template';
