import { useState } from "react";
import { useNavigate, Link } from "react-router-dom";
import { Form, Input, Button, Alert, Typography, Card } from "antd";
import { PhoneOutlined, LockOutlined } from "@ant-design/icons";
import { useAuth } from "../context/AuthContext";

const { Title, Text } = Typography;

export default function Login() {
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const { login } = useAuth();
  const navigate = useNavigate();

  const onFinish = async ({ phone_number, password }) => {
    setError("");
    setLoading(true);
    try {
      await login(phone_number, password);
      navigate("/dashboard");
    } catch (err) {
      const detail =
        err.response?.data?.detail || "Login failed. Check your credentials.";
      setError(typeof detail === "string" ? detail : "Login failed.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-gradient-to-br from-green-50 to-emerald-100 p-4">
      <Card className="w-full max-w-md shadow-2xl rounded-2xl border-0">
        <div className="text-center mb-6">
          <div className="text-5xl mb-2">💳</div>
          <Title level={3} className="!mb-0 !text-emerald-800">
            PesaFlow
          </Title>
          <Text type="secondary">Sign in to your wallet</Text>
        </div>

        {error && (
          <Alert message={error} type="error" showIcon className="mb-4" closable onClose={() => setError("")} />
        )}

        <Form layout="vertical" onFinish={onFinish} size="large" autoComplete="off">
          <Form.Item
            name="phone_number"
            label="Phone Number"
            rules={[
              { required: true, message: "Enter your phone number" },
              { pattern: /^254\d{9}$/, message: "Format: 254712345678" },
            ]}
          >
            <Input prefix={<PhoneOutlined />} placeholder="254712345678" />
          </Form.Item>

          <Form.Item
            name="password"
            label="Password"
            rules={[{ required: true, message: "Enter your password" }]}
          >
            <Input.Password prefix={<LockOutlined />} placeholder="••••••••" />
          </Form.Item>

          <Form.Item className="!mb-2">
            <Button type="primary" htmlType="submit" loading={loading} block className="!bg-emerald-600 !hover:bg-emerald-700 !border-emerald-600 !h-11 !rounded-lg !text-base !font-medium">
              Sign In
            </Button>
          </Form.Item>
        </Form>

        <div className="text-center mt-4">
          <Text type="secondary">
            No account?{" "}
            <Link to="/register" className="!text-emerald-600 font-medium">
              Register here
            </Link>
          </Text>
        </div>
      </Card>
    </div>
  );
}