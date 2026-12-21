{{- define "opsfabric.name" -}}{{ .Chart.Name }}{{- end -}}
{{- define "opsfabric.fullname" -}}{{ printf "%s-%s" .Release.Name .Chart.Name | trunc 63 | trimSuffix "-" }}{{- end -}}
