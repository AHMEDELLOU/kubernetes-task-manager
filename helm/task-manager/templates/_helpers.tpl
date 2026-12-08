{{- define "tm.name" -}}
{{- .Release.Name | trunc 45 | trimSuffix "-" -}}
{{- end -}}
