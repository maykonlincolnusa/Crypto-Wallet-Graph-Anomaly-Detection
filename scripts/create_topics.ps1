docker exec redpanda-wallet-stream rpk topic create wallet-transactions -p 6 -r 1
docker exec redpanda-wallet-stream rpk topic create wallet-alerts -p 3 -r 1
docker exec redpanda-wallet-stream rpk topic list
