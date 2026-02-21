import torch
import mlflow


def main():
    print("AgriSafe ML Engine")
    print(f"  PyTorch version : {torch.__version__}")
    print(f"  CUDA available  : {torch.cuda.is_available()}")
    print(f"  MLflow version  : {mlflow.__version__}")


if __name__ == "__main__":
    main()
