FROM --platform=$BUILDPLATFORM golang:1.25-alpine AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN --mount=type=cache,target=/go/pkg/mod \
    go mod download
COPY . .
ARG TARGETOS TARGETARCH
RUN --mount=type=cache,target=/go/pkg/mod \
    --mount=type=cache,target=/root/.cache/go-build \
    CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -ldflags="-s -w" -o /out/boots ./cmd/boots

FROM alpine:3.22
RUN apk add --no-cache ca-certificates \
    && addgroup -S -g 1001 app && adduser -S -u 1001 -G app app
COPY --from=build /out/boots /usr/local/bin/boots
USER app
EXPOSE 8080
ENTRYPOINT ["boots"]
